"""policy and value networks.

actor (decentralised): each candidate action of the deciding cart is a token;
a transformer encoder lets candidates attend to each other, a pointer head
scores each one (kool et al. 2019 style). sizes are variable, so one network
serves any number of harvesters and carts.

critic (centralised, ctde as in mappo, yu et al. 2022): attention pooling over
every harvester and cart token plus global features.
"""
from __future__ import annotations

import torch
from torch import nn

from ..decision.dispatch import NF
from .env import CF, GF, HF


def mlp(i, h, o):
    return nn.Sequential(nn.Linear(i, h), nn.ReLU(), nn.Linear(h, o))


class Actor(nn.Module):
    def __init__(self, d: int = 64, heads: int = 4, layers: int = 2, attention: bool = True):
        super().__init__()
        self.attention = attention
        self.embed = mlp(NF, d, d)
        if attention:
            layer = nn.TransformerEncoderLayer(d, heads, 2 * d, dropout=0.0, batch_first=True)
            self.enc = nn.TransformerEncoder(layer, layers, enable_nested_tensor=False)
        self.head = mlp(d, d, 1)

    def forward(self, cand: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        """cand (B, A, NF), mask (B, A) true for real candidates -> logits (B, A)."""
        x = self.embed(cand)
        if self.attention:
            x = self.enc(x, src_key_padding_mask=~mask)
        logits = self.head(x).squeeze(-1)
        return logits.masked_fill(~mask, -1e9)


class Critic(nn.Module):
    def __init__(self, d: int = 64, heads: int = 4):
        super().__init__()
        self.h = mlp(HF, d, d)
        self.c = mlp(CF, d, d)
        self.g = mlp(GF, d, d)
        self.attn = nn.MultiheadAttention(d, heads, batch_first=True)
        self.out = mlp(2 * d, d, 1)

    def forward(self, htok, hmask, ctok, cmask, g) -> torch.Tensor:
        tok = torch.cat([self.h(htok), self.c(ctok)], 1)
        mask = torch.cat([hmask, cmask], 1)
        q = self.g(g).unsqueeze(1)
        pooled, _ = self.attn(q, tok, tok, key_padding_mask=~mask)
        return self.out(torch.cat([pooled.squeeze(1), q.squeeze(1)], -1)).squeeze(-1)


def pad(arrays, width: int | None = None):
    """stack variable-length (n_i, f) arrays into (B, n_max, f) plus a mask."""
    n = width or max(a.shape[0] for a in arrays)
    f = arrays[0].shape[1]
    out = torch.zeros(len(arrays), n, f)
    mask = torch.zeros(len(arrays), n, dtype=torch.bool)
    for i, a in enumerate(arrays):
        out[i, :a.shape[0]] = torch.as_tensor(a)
        mask[i, :a.shape[0]] = True
    return out, mask


def batch_obs(obs: list[dict]) -> dict:
    cand, cmask = pad([o["cand"] for o in obs])
    ht, hm = pad([o["htok"] for o in obs])
    ct, cm = pad([o["ctok"] for o in obs])
    g = torch.as_tensor(__import__("numpy").stack([o["g"] for o in obs]))
    return {"cand": cand, "cmask": cmask, "htok": ht, "hmask": hm, "ctok": ct, "ctmask": cm, "g": g}
