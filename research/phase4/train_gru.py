"""Train a separate sequence model. Reproduce the same Phase 3 training slice."""

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch
from safetensors.torch import save_file
from torch import nn
from torch.nn import functional as F

from corpus import SEED, partition, prepare
from neural import PAD, Transliterator, tensorize, vocab

cache, dest = map(Path, sys.argv[1:3])
quick = sys.argv[3] == "quick"
device = torch.device(sys.argv[4])
torch.set_num_threads(min(3, os.cpu_count() or 1))
EPOCHS = 3 if quick else 10
prepare(cache)
parts = partition(cache, quick)
av, ev = map(vocab, zip(*parts["train"]))


def sync():
    if device.type == "cuda":
        torch.cuda.synchronize()


torch.manual_seed(SEED)
net = Transliterator(av, ev).to(device)
optim = torch.optim.AdamW(net.parameters(), lr=0.004)
src_train, tgt_train = zip(*parts["train"])
X = tensorize(src_train, av, device)
Y = tensorize(tgt_train, ev, device, True)
loss_trace = []
sync()
start = time.perf_counter()
for epoch in range(EPOCHS):
    net.train()
    running = torch.zeros((), device=device)
    for ids in torch.randperm(len(X), device=device).split(256):
        gold = Y[ids, 1:]
        optim.zero_grad(set_to_none=True)
        logits = net(X[ids], Y[ids, :-1])
        total = F.cross_entropy(logits.transpose(1, 2), gold, ignore_index=PAD, reduction="sum")
        (total / gold.ne(PAD).sum()).backward()
        nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        optim.step()
        running += total.detach()
    value = float((running / Y[:, 1:].ne(PAD).sum()).item())
    assert np.isfinite(value)
    loss_trace.append(value)
    print(
        f"Epoch {epoch + 1:2d}/{EPOCHS}   train loss per character {value:.4f}",
        flush=True,
    )
sync()
train_seconds = time.perf_counter() - start
net.eval()
print("Training seconds", round(train_seconds, 2))

save_file(
    {k: v.cpu().contiguous() for k, v in net.state_dict().items()},
    str(dest / "gru.safetensors"),
)
(dest / "alphabet.json").write_text(json.dumps(dict(ar=av, en=ev)))
(dest / "training.json").write_text(
    json.dumps(dict(seconds=train_seconds, loss=loss_trace, device=str(device)))
)
