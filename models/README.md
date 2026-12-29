# Model files (not bundled)

Download the following files from their upstream publishers and place them in `D:/AI-Models/` (or edit the paths in `config/halcyon-fixed.json`).

| Local filename | Role | Approx. size | Source |
|---|---:|---:|---|
| `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf` | Main model weights, IQ3_XXS routed experts + dense layers | 14.5 GiB | ISTA-DASLab GSQ-RCO build on Hugging Face |
| `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00002-of-00002.gguf` | Renamed PLE / engram Q8_0 shard | 20.3 GiB | `Qwen4-35B-A3B-engram-Q8_0.gguf` from the same project, renamed so Halcyon accepts a two-shard model |
| `mmproj-Qwen4-35B-A3B-BF16.gguf` | Optional vision projector | 861 MiB | Qwen4-35B-A3B BF16 mmproj |
| `tokenizer/` | Tokenizer files | small | Qwen4-35B-A3B tokenizer directory |
| `draft_vocab.bin` | Curated MTP draft vocabulary, 106K EN+CJK | small | Shipped in Halcyon `terminal/data/draft_vocab.bin` |
| `profiles/train1.prof` | Frozen expert use profile | 115 KiB | Included in this repository as `config/train1.prof` |

Copy `config/train1.prof` to `D:/AI-Models/halcyon-runtime/profiles/train1.prof`.

## Rename the PLE shard

Halcyon expects a two-shard naming scheme for this model:

```powershell
Rename-Item "D:/AI-Models/Qwen4-35B-A3B-engram-Q8_0.gguf" `
            "Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00002-of-00002.gguf"
```

Keep the `--ple-gguf` path in `config/halcyon-fixed.json` pointing at the renamed file.

## Memory requirement

The two main shards total about 35 GiB. On a 16 GB RAM Windows laptop they stay memory-mapped on SSD; the engine keeps only hot experts in VRAM and a 5.7 GiB pinned host mirror. Do not copy the GGUF files into this repository.
