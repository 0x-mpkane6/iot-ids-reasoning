"""Per-flow neural baselines: the ordered feature axis is not elapsed time."""
import numpy as np
import torch
from torch import nn


class FlowNetwork(nn.Module):
    def __init__(self, input_size, class_count, config):
        super().__init__()
        self.kind = config["architecture"]
        if self.kind in {"CNN", "CNN_LSTM"}:
            channels = config["channels"]
            kernel = config["kernel_size"]
            self.conv = nn.Sequential(
                nn.Conv1d(1, channels[0], kernel, padding=kernel // 2), nn.ReLU(),
                nn.Conv1d(channels[0], channels[1], kernel, padding=kernel // 2), nn.ReLU(),
                nn.MaxPool1d(2), nn.Dropout(config["dropout"]),
            )
            representation_size = channels[1] * (input_size // 2)
        if self.kind in {"LSTM", "CNN_LSTM"}:
            self.recurrent = nn.LSTM(
                1 if self.kind == "LSTM" else config["channels"][-1],
                config["hidden_size"], num_layers=config["num_layers"], batch_first=True,
            )
            representation_size = config["hidden_size"]
        self.head = nn.Sequential(
            nn.Linear(representation_size, config["dense_units"]), nn.ReLU(),
            nn.Dropout(config["dropout"]), nn.Linear(config["dense_units"], class_count),
        )

    def forward(self, x):
        if self.kind == "LSTM":
            z = x.unsqueeze(-1)  # [flow, feature_position, 1]
        else:
            z = self.conv(x.unsqueeze(1))
            z = z.flatten(1) if self.kind == "CNN" else z.transpose(1, 2)
        if self.kind in {"LSTM", "CNN_LSTM"}:
            z = self.recurrent(z)[0][:, -1, :]
        return self.head(z)


class NeuralPredictor:
    """Sklearn-like inference interface; includes train-fitted standardization."""
    def __init__(self, checkpoint):
        self.features = checkpoint["features"]
        self.classes_ = np.asarray(checkpoint["classes"])
        self.mean = np.asarray(checkpoint["scaler_mean"], dtype=np.float64)
        self.scale = np.asarray(checkpoint["scaler_scale"], dtype=np.float64)
        self.batch_size = checkpoint["metadata"]["parameters"]["batch_size"]
        torch.set_num_threads(checkpoint["metadata"]["parameters"]["num_threads"])
        self.network = FlowNetwork(len(self.features), len(self.classes_), checkpoint["metadata"]["parameters"])
        self.network.load_state_dict(checkpoint["state_dict"])
        self.network.eval()

    def predict_proba(self, x):
        if hasattr(x, "columns"):
            if list(x.columns) != self.features:
                raise ValueError("Input column order does not match saved features")
            x = x.to_numpy(dtype=np.float32)
        else:
            x = np.asarray(x, dtype=np.float32)
        if x.ndim != 2 or x.shape[1] != len(self.features) or not np.isfinite(x).all():
            raise ValueError("Expected finite [number_of_flows, number_of_features] input")
        # Match StandardScaler.transform on float32, including rounding after
        # subtraction and division (rather than a single final float32 cast).
        x = x.copy()
        x -= self.mean
        x /= self.scale
        x = torch.from_numpy(x)
        with torch.inference_mode():
            return torch.cat([self.network(batch).softmax(1) for batch in x.split(self.batch_size)]).numpy()

    def predict(self, x):
        return self.classes_[self.predict_proba(x).argmax(1)]
