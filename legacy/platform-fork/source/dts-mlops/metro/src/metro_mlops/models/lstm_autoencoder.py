#!/usr/bin/env python3
"""LSTM AutoEncoder model definition."""

from __future__ import annotations

import torch
import torch.nn as nn


class LSTMAutoEncoder(nn.Module):
    """A simple sequence-to-sequence LSTM autoencoder."""

    def __init__(
        self,
        input_size: int,
        hidden_size: int = 64,
        latent_size: int = 16,
        num_layers: int = 1,
        bidirectional: bool = False,
    ) -> None:
        super().__init__()
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.latent_size = latent_size
        self.num_layers = num_layers
        self.bidirectional = bidirectional
        self.num_directions = 2 if bidirectional else 1

        self.encoder = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            bidirectional=bidirectional,
            batch_first=True,
        )
        self.to_latent = nn.Linear(hidden_size * self.num_directions, latent_size)
        self.from_latent = nn.Linear(latent_size, latent_size)

        self.decoder = nn.LSTM(
            input_size=latent_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
        )
        self.output = nn.Linear(hidden_size, input_size)

    def encode(self, x: torch.Tensor) -> torch.Tensor:
        _, (h_n, _) = self.encoder(x)
        if self.bidirectional:
            h_last = torch.cat((h_n[-2], h_n[-1]), dim=1)
        else:
            h_last = h_n[-1]
        return self.to_latent(h_last)

    def decode(self, latent: torch.Tensor, seq_len: int) -> torch.Tensor:
        repeated = self.from_latent(latent).unsqueeze(1).repeat(1, seq_len, 1)
        decoded, _ = self.decoder(repeated)
        return self.output(decoded)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        latent = self.encode(x)
        return self.decode(latent, x.size(1))
