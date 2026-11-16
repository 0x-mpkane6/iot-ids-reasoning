"""Train IDS baselines on the existing split; choose neural checkpoints on validation."""
import argparse
import copy
from pathlib import Path
import random
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
from threadpoolctl import threadpool_limits

from scripts.RandomForest.common import ROOT, load_data, read_json, sha256, versions, write_json
from scripts.ids_models.runtime import load_bundle
from scripts.ids_models.frozen import protect_output, verify_model_config

CONFIGS = {"DecisionTree": "dt", "KNN": "knn", "CNN": "cnn", "LSTM": "lstm", "CNN_LSTM": "cnn_lstm"}


def fit_neural(name, config, data_config, train_frame, x, y, metadata):
    import torch
    from torch import nn
    from scripts.ids_models.neural import FlowNetwork, transform_features
    seed = config["random_state"]
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.set_num_threads(config["num_threads"])
    torch.use_deterministic_algorithms(True)
    labels = data_config["classes"]
    validation_path = ROOT / data_config["output_dir"] / "validation.csv"
    vf, vx, vy = load_data(validation_path, data_config["features"], data_config["target"], labels)
    if set(train_frame.row_id) & set(vf.row_id):
        raise ValueError("Train/validation row IDs overlap")
    transformed = transform_features(x, config.get("preprocessing"))
    scaler = StandardScaler().fit(transformed)
    tx = torch.from_numpy(scaler.transform(transformed).astype(np.float32))
    tvx = torch.from_numpy(scaler.transform(transform_features(vx, config.get("preprocessing"))).astype(np.float32))
    ty = torch.tensor([labels.index(label) for label in y], dtype=torch.long)
    validation_y = np.asarray([labels.index(label) for label in vy])
    weights = None
    if config["class_weight"] == "balanced":
        weights = torch.tensor(len(y) / (len(labels) * np.bincount(ty.numpy(), minlength=len(labels))), dtype=torch.float32)
    elif config["class_weight"] is not None:
        raise ValueError("Supported neural class weights: balanced or null")
    model = FlowNetwork(len(data_config["features"]), len(labels), config)
    optimizer = torch.optim.Adam(model.parameters(), lr=config["learning_rate"], weight_decay=config["weight_decay"])
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="max", factor=0.5, patience=config.get("lr_scheduler_patience", 3))
    criterion = nn.CrossEntropyLoss(weight=weights)
    history, best_state = [], None
    best_score, best_epoch, stale = -1.0, 0, 0
    started = time.perf_counter()
    for epoch in range(1, config["epochs"] + 1):
        epoch_start = time.perf_counter()
        model.train()
        loss_sum = 0.0
        for indices in torch.randperm(len(ty)).split(config["batch_size"]):
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(tx[indices]), ty[indices])
            if not torch.isfinite(loss):
                raise ValueError("Non-finite neural training loss")
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            optimizer.step()
            loss_sum += float(loss.detach()) * len(indices)
        model.eval()
        with torch.inference_mode():
            predicted = torch.cat([model(batch).argmax(1) for batch in tvx.split(config["batch_size"])]).numpy()
        score = f1_score(validation_y, predicted, average="macro", zero_division=0)
        scheduler.step(score)
        history.append({"epoch": epoch, "train_weighted_batch_loss": loss_sum / len(ty),
                        "learning_rate": optimizer.param_groups[0]["lr"],
                        "validation_accuracy": accuracy_score(validation_y, predicted),
                        "validation_macro_f1": score, "epoch_seconds": time.perf_counter() - epoch_start})
        print(f"{name} epoch {epoch}/{config['epochs']}: loss={history[-1]['train_weighted_batch_loss']:.4f}, val_macro_f1={score:.4f}", flush=True)
        if score > best_score + config["min_delta"]:
            best_score, best_epoch = float(score), epoch
            best_state = copy.deepcopy(model.state_dict())
            stale = 0
        else:
            stale += 1
        if stale >= config["patience"]:
            break
    metadata.update({"train_seconds": time.perf_counter() - started,
                     "parameter_count": sum(p.numel() for p in model.parameters()),
                     "epochs_completed": len(history), "best_epoch": best_epoch,
                     "best_validation_macro_f1": best_score, "history": history,
                     "validation_csv_sha256": sha256(validation_path),
                     "preprocessing": {"transform": config.get("preprocessing"), "scaling": "StandardScaler fit on train only", "input_representation": config["input_representation"]}})
    metadata["versions"]["torch"] = str(torch.__version__)
    metadata["notes"] += [
        "Validation selects checkpoint and early stopping; test is never loaded during training.",
        "Each flow supplies an ordered feature sequence; positions are feature columns, not time steps between flows.",
        "Architecture and input representation are implementation choices; not an exact reconstruction of undocumented paper details.",
        "Loss averages weighted batch means; it is a training diagnostic, not globally weighted dataset loss."
    ]
    checkpoint = {"format_version": 1, "state_dict": best_state, "features": data_config["features"],
                  "target": data_config["target"], "classes": labels,
                  "scaler_mean": scaler.mean_.tolist(), "scaler_scale": scaler.scale_.tolist(),
                  "metadata": metadata}
    return checkpoint


def main(name):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-config", type=Path, default=ROOT / "configs/iotid20.json")
    parser.add_argument("--model-config", type=Path, default=ROOT / "configs" / f"{CONFIGS[name]}.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "models" / name)
    parser.add_argument("--overwrite-frozen", action="store_true", help="Explicitly replace a frozen baseline")
    args = parser.parse_args()
    protect_output(name, args.output_dir, "train", args.overwrite_frozen)
    verify_model_config(name, args.model_config)
    config, data_config = read_json(args.model_config), read_json(args.data_config)
    features, target = data_config["features"], data_config["target"]
    path = ROOT / data_config["output_dir"] / "train.csv"
    frame, x, y = load_data(path, features, target, data_config["classes"])
    metadata = {"model": name, "parameters": config, "data_config": data_config,
                "features": features, "target": target, "report_class_order": data_config["classes"],
                "normal_class": "Normal", "input_dtype": "float32", "versions": versions(),
                "training_rows": len(frame), "training_class_counts": y.value_counts().to_dict(),
                "train_csv_sha256": sha256(path),
                "notes": ["Uses the existing fixed split; probabilities are not calibrated.",
                          "Identifiers, row_id, and target labels are excluded from model input."]}
    print(f"Training {name}: {len(frame):,} rows, {len(features)} features", flush=True)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if name in {"DecisionTree", "KNN"}:
        if name == "DecisionTree":
            model = DecisionTreeClassifier(**config)
        else:
            model = make_pipeline(StandardScaler(), KNeighborsClassifier(**config))
        started = time.perf_counter()
        with threadpool_limits(limits=4):
            model.fit(x, y)
        metadata.update({"train_seconds": time.perf_counter() - started,
                         "classes": model.classes_.tolist(),
                         "preprocessing": {"scaling": "none" if name == "DecisionTree" else "StandardScaler fit on train only"}})
        model_path = args.output_dir / f"{name}.joblib"
        joblib.dump({"model": model, "features": features, "target": target,
                     "classes": model.classes_.tolist(), "metadata": metadata}, model_path, compress=3)
        before = model.predict_proba(x.iloc[:32])
    else:
        import torch
        checkpoint = fit_neural(name, config, data_config, frame, x, y, metadata)
        model_path = args.output_dir / f"{name}.pt"
        torch.save(checkpoint, model_path)
        from scripts.ids_models.neural import NeuralPredictor
        before = NeuralPredictor(checkpoint).predict_proba(x.iloc[:32])
    restored = load_bundle(model_path)
    np.testing.assert_allclose(before, restored["model"].predict_proba(x.iloc[:32]), rtol=1e-6, atol=1e-7)
    metadata["classes"] = restored["classes"]
    metadata.update({"model_file_bytes": model_path.stat().st_size, "model_sha256": sha256(model_path),
                     "reload_check": "predict_proba identical within tolerance on 32 training rows"})
    write_json(args.output_dir / "training.json", metadata)
    if "history" in metadata:
        pd.DataFrame(metadata["history"]).to_csv(args.output_dir / "history.csv", index=False)
    print(f"Saved {model_path}; training time {metadata['train_seconds']:.2f}s", flush=True)


if __name__ == "__main__":
    raise SystemExit("Use scripts/<ModelName>/train.py")
