"""Optional neural inference. Loaded only for paths that need it."""

import numpy as np
import torch
from rapidfuzz import process
from rapidfuzz.distance import Levenshtein
from safetensors.torch import load_file
from torch import nn
from torch.nn import functional as F

PAD, BOS, EOS, UNK = 0, 1, 2, 3


def vocab(strings):
    return {c: i + 4 for i, c in enumerate(sorted(set("".join(strings))))}


def tensorize(strings, alphabet, device, target=False):
    rows = [([BOS] if target else []) + [alphabet.get(c, UNK) for c in s] + [EOS] for s in strings]
    width = max(map(len, rows))
    t = torch.full((len(rows), width), PAD, dtype=torch.long)
    for i, v in enumerate(rows):
        t[i, : len(v)] = torch.tensor(v)
    return t.to(device)


class Transliterator(nn.Module):
    def __init__(self, av, ev):
        super().__init__()
        self.decode = {i: c for c, i in ev.items()}
        self.a = nn.Embedding(len(av) + 4, 48, padding_idx=PAD)
        self.e = nn.Embedding(len(ev) + 4, 48, padding_idx=PAD)
        self.encoder = nn.GRU(48, 128, batch_first=True)
        self.decoder = nn.GRU(48, 128, batch_first=True)
        self.out = nn.Linear(128, len(ev) + 4)

    def encode(self, x):
        z, _ = self.encoder(self.a(x))
        last = x.ne(PAD).sum(1) - 1
        return z[torch.arange(x.size(0), device=x.device), last].unsqueeze(0).contiguous()

    def forward(self, x, y):
        z, _ = self.decoder(self.e(y), self.encode(x))
        return self.out(z)

    @torch.inference_mode()
    def generate(self, x):
        h = self.encode(x)
        token = torch.full((len(x), 1), BOS, device=x.device, dtype=torch.long)
        result = []
        for _ in range(21):
            z, h = self.decoder(self.e(token), h)
            logits = self.out(z)
            logits[:, :, [BOS, PAD, UNK]] = -torch.inf
            token = logits.argmax(-1)
            result.append(token)
        ids = torch.cat(result, 1).cpu().tolist()
        return [
            "".join(self.decode.get(i, "") for i in row[: row.index(EOS) if EOS in row else 20])
            for row in ids
        ]


class GRU:
    def __init__(self, weights, alphabet, device):
        self.device = device
        self.av = alphabet["ar"]
        self.net = Transliterator(self.av, alphabet["en"])
        self.net.load_state_dict(load_file(str(weights), device="cpu"))
        self.net.to(device).eval()

    def __call__(self, A, E):
        strings = self.net.generate(tensorize(A, self.av, self.device))
        return process.cdist(strings, E, scorer=Levenshtein.normalized_similarity, dtype=np.float64)


class Mini:
    def __init__(self, folder, device):
        from transformers import AutoModel, AutoTokenizer

        self.device = device
        self.tok = AutoTokenizer.from_pretrained(
            str(folder), local_files_only=True, trust_remote_code=False
        )
        self.net = (
            AutoModel.from_pretrained(
                str(folder),
                local_files_only=True,
                trust_remote_code=False,
                use_safetensors=True,
            )
            .to(device)
            .eval()
        )

    @torch.inference_mode()
    def __call__(self, A, E):
        inp = self.tok(A + E, padding=True, truncation=True, max_length=64, return_tensors="pt").to(
            self.device
        )
        mask = inp.attention_mask.unsqueeze(-1)
        z = self.net(**inp).last_hidden_state
        z = F.normalize((z * mask).sum(1) / mask.sum(1).clamp_min(1), dim=1).cpu().numpy()
        return np.clip(z[: len(A)] @ z[len(A) :].T, 0, 1)
