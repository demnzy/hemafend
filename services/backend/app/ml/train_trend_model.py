"""
Train the lightweight PyTorch HemaTrendNet on synthetic hypertension time-series windows.
Run: python -m app.ml.train_trend_model
"""

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from app.ml.trend_model import MODEL_WEIGHTS_PATH, TREND_LABELS, WINDOW_SIZE, HemaTrendNet


def generate_synthetic_dataset(samples_per_class: int = 400, seed: int = 42):
    rng = np.random.default_rng(seed)
    X_list, y_list = [], []

    for label_idx, label in enumerate(TREND_LABELS):
        for _ in range(samples_per_class):
            if label == "STABLE":
                sys = rng.normal(118, 4, WINDOW_SIZE)
                dia = rng.normal(76, 3, WINDOW_SIZE)
                hr = rng.normal(70, 4, WINDOW_SIZE)
            elif label == "RISING_DRIFT":
                base = rng.uniform(122, 136)
                slope = rng.uniform(3.5, 7.0)
                sys = base + np.arange(WINDOW_SIZE) * slope + rng.normal(0, 2, WINDOW_SIZE)
                dia = (base * 0.63) + np.arange(WINDOW_SIZE) * (slope * 0.5) + rng.normal(0, 2, WINDOW_SIZE)
                hr = rng.normal(78, 5, WINDOW_SIZE)
            elif label == "ERRATIC_VARIABILITY":
                sys = rng.normal(142, 18, WINDOW_SIZE)
                dia = rng.normal(88, 12, WINDOW_SIZE)
                hr = rng.normal(85, 12, WINDOW_SIZE)
            elif label == "ELEVATED_SUSTAINED":
                sys = rng.normal(rng.uniform(138, 162), 4, WINDOW_SIZE)
                dia = rng.normal(rng.uniform(88, 102), 3, WINDOW_SIZE)
                hr = rng.normal(76, 5, WINDOW_SIZE)
            else:  # ACUTE_CRISIS
                sys = rng.normal(172, 10, WINDOW_SIZE)
                sys[-1] = rng.uniform(182, 215)
                dia = rng.normal(108, 6, WINDOW_SIZE)
                dia[-1] = rng.uniform(118, 135)
                hr = rng.normal(102, 10, WINDOW_SIZE)

            pp = np.maximum(sys - dia, 10.0)
            feats = np.stack([sys / 200.0, dia / 130.0, hr / 150.0, pp / 100.0], axis=-1)
            X_list.append(feats.astype(np.float32))
            y_list.append(label_idx)

    X = np.array(X_list, dtype=np.float32)
    y = np.array(y_list, dtype=np.int64)
    return X, y


def train(epochs: int = 25, batch_size: int = 64):
    X, y = generate_synthetic_dataset()
    dataset = TensorDataset(torch.from_numpy(X), torch.from_numpy(y))
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=True)

    model = HemaTrendNet()
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=3e-3)

    model.train()
    for epoch in range(1, epochs + 1):
        total_loss = 0.0
        correct = 0
        for bx, by in loader:
            optimizer.zero_grad()
            logits = model(bx)
            loss = criterion(logits, by)
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * bx.size(0)
            correct += (logits.argmax(dim=-1) == by).sum().item()

        if epoch in (1, 10, epochs):
            acc = correct / len(dataset)
            print(f"Epoch {epoch:02d}/{epochs} | Loss: {total_loss/len(dataset):.4f} | Acc: {acc:.3f}")

    MODEL_WEIGHTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), MODEL_WEIGHTS_PATH)
    print(f"Saved trained PyTorch model to {MODEL_WEIGHTS_PATH}")


if __name__ == "__main__":
    train()
