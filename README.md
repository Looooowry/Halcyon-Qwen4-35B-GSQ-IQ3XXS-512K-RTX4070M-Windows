# Halcyon Qwen4-35B 在 RTX 4070 Laptop (Windows) 上的部署

本仓库提供 **Qwen4-35B-A3B GSQ-RCO IQ3_XXS** 在 **Halcyon / PolyStrata** 上的 Windows 11 部署记录、源码补丁、调优后的运行配置、真实基准数据，以及本地化为中文的原版 PolyStrata 网页聊天界面。

- 本仓库**不包含模型权重**，下载清单见 `models/README.md`。
- 目标机器：RTX 4070 Laptop 8 GB（WDDM 可用约 6.9 GB）、Ryzen 7 8845H、16 GB 内存、Windows 11。
- 上下文长度：**512K**，KV 缓存使用 NVFP4。
- 当前配置实测：
  - 长上下文编码代理基准：**82.0 tok/s**（T1 长推理 1000 tokens）/ **90.4 tok/s**（T2 25K 冷提示 + 600 tokens）。
  - 快速代码/文字基准：代码首轮 74.8、次轮 **102.3 tok/s**；中文散文首轮 63.5、次轮 77.3 tok/s。
  - 此前用旧配置在真实长程编码代理会话（DeepSeek Harness）中实测加权解码 **77.0 tok/s**（7 请求 / 35,350 tokens）。

## 实测结果

### 当前固定配置（`config/halcyon-fixed.json`，2026-12-30 晚）

锁页镜像 6.30 GiB（5,381 个冷专家常驻内存）、显存专家 4,051、原生零拷贝草稿头、随机 MTP + Leviathan 无损采样、`STRATA_POLY_MTP_DRAW_TEMP=0.6`。

| 基准 | 测试内容 | 速度 | 草稿接受率 |
|---|---|---:|---:|
| `bench_long_agent` T1 | 代理长推理，1000 tokens | **82.0 tok/s** | 77.4% |
| `bench_long_agent` T2 | 25K 冷提示 + 600 tokens | **90.4 tok/s** | 93.1% |
| `bench_fast` 代码首轮 | 500 tokens | 74.8 tok/s | 65.1% |
| `bench_fast` 代码次轮 | 500 tokens | **102.3 tok/s** | 80.0% |
| `bench_fast` 中文散文首轮 | 350 tokens | 63.5 tok/s | 64.8% |
| `bench_fast` 中文散文次轮 | 350 tokens | 77.3 tok/s | 52.8% |

同一套基准的上一版配置（草稿温度 0.4）为 T1 66.1 / T2 71.4 tok/s；草稿温度 0.6 使接受率从约 44–70% 提高到约 65–93%，长基准提升约 **24–27%**。

### 历史真实会话（DeepSeek Harness，2026-12-30 01:27，上一版配置）

7 个请求、生成 35,350 tokens、解码 459.1 s，加权 **77.0 tok/s**；含读取提示 47.5 s 合计 69.8 tok/s。监控面板的 77 tok/s 为精确加权，聊天页面 81 tok/s 是滑动窗口显示口径。逐条数据见 `docs/BENCHMARKS.md`。

需要说明：Windows 的 WDDM 把可用显存限制在约 6.9 GB，16 GB 内存也装不下全部 10,496 个专家；剩余差距和瓶颈见 `docs/WINDOWS-NOTES.md`。

## 做了哪些优化

1. **MTP 草稿温度 0.6（`STRATA_POLY_MTP_DRAW_TEMP=0.6`）**
   只改变随机 MTP 草稿提案的锐度，目标采样仍由 Leviathan 精确拒绝采样保证：草稿按 `min(1, p/q)` 接受，拒绝后从残差 `max(0, p−q)` 采样，最终输出分布严格等于目标模型。接受率大幅提高，速度提升约 20–27%。
2. **随机 MTP 草稿 + 严格 Leviathan 拒绝采样**
   `STRATA_POLY_STOCHASTIC_MTP=1` 配合 `STRATA_POLY_LEVIATHAN=1`，不牺牲输出质量。
3. **上游自适应 MTP 窗口**
   移除旧的 `STRATA_SPEC_FIXED` 与 `STRATA_POLY_MTP_CUM=0` 覆盖，由自适应门控决定草稿窗口。
4. **原生零拷贝草稿头（移除 `--draft-head-q4`）**
   草稿提案更准，且无需把 Q4 草稿头放进显存，显存专家由 3,948 增至 4,051。
5. **满额锁页镜像与启动内存预检**
   `STRATA_POLY_MIRROR_MAX_GIB=6.3`、`STRATA_POLY_MIRROR_HEADROOM_MIB=1024`；`scripts/preflight_ram.py` 在启动前检查可用内存，低于 8.2 GiB 会提示关闭程序并最多等待 45 秒，避免镜像被自动压缩导致掉速 20% 以上。
6. **为长代理会话加入解码检查点**
   `--prompt-cache-every 2048`、`--prompt-cache 4`、`--park-checkpoints 2`。
7. **训练并冻结专家 profile**
   `profiles/train1.prof` 配合 `STRATA_POLY_PROFILE_RO=1`，专家放置跨轮稳定。
8. **Windows 特定修复**
   `--prompt-batch 1024` 给专家池留显存，`vision.elastic=true` 避免启动预加载 CPU 视觉编码器，`STRATA_POLY_LOCK_STATIC=1` 规避上游后台锁线程在 Windows 上的死锁。
9. **原版 Strata 网页聊天界面，汉化为中文**
   完整的 PolyStrata v0.2.19 网页界面（会话列表、搜索、重命名、删除、编辑/回退/分支、回答中继续发送、KaTeX 公式、HTML/SVG 预览、模型加载/卸载、深色主题），挂载在 `/chat`。详见 `docs/WEB-UI.md`。

## 仓库结构

```text
config/
  halcyon-fixed.json            当前采用的运行配置（按自己机器修改路径）
  train1.prof                   冻结的专家使用 profile
patches/
  halcyon-engine-windows.patch  Windows 引擎修复补丁，基于 Skyrayss/halcyon 1416947
  halcyon-server-chat-route.patch  给 Halcyon 服务端增加 /chat 路由
web-overlay/
  terminal/serve/web/           原版 PolyStrata 聊天界面资源，扁平化为 web/stc-*
scripts/
  start-halcyon.cmd             Windows 启动脚本
  preflight_ram.py              启动前可用内存预检
  open_chat_when_ready.py       服务就绪后自动打开 /chat
bench/
  direct_bench.py               直连引擎 stdin/stdout 基准工具
  bench_long_agent.py           长上下文编码代理基准
  bench_fast.py                 代码/文字任务快速配对基准
  server_long_test.py           服务端多轮 HTTP 测试
  results/                      关键基准的原始结果 JSON
docs/
  SETUP.md                      分步部署说明
  BENCHMARKS.md                 测试数据、方法与注意事项
  WINDOWS-NOTES.md              源码补丁与 Windows 平台问题记录
  WEB-UI.md                     网页聊天界面说明
models/README.md                需要自行下载的模型文件清单（未随仓库分发）
screenshots/chat-ui.png         中文聊天界面截图
```

## 快速开始

1. 按 `models/README.md` 下载模型文件（约 36 GB）。
2. 克隆 Halcyon 并切换到提交 `1416947217f53ec5cb2c674aaba0964e45ac8bb2`，应用两个补丁，再把 `web-overlay` 覆盖进源码目录。
3. 编译 `strata-poly.exe`，连同运行时 DLL 放到 `engine-poly/`。
4. 把 `config/halcyon-fixed.json` 和 `scripts/` 复制到自己的 `D:/AI-Models` 目录结构下，路径不同就相应修改。
5. 启动前关闭占内存的程序，让可用内存不低于 8.2 GiB；双击 `start-halcyon.cmd`。
6. 打开 `http://127.0.0.1:8081/chat` 使用中文聊天界面，`http://127.0.0.1:8081/` 是英文监控面板。

完整命令和编码工具接入方式见 `docs/SETUP.md`。

## 注意事项

- **输出质量**：草稿温度只影响提案分布，最终 token 由 Leviathan 精确拒绝采样按目标模型分布选出；模型权重未做任何修改或重新量化。GPU/CPU 专家路径的浮点末位差异与 temperature=1.0 的随机性会让每次回答措辞不同，属于正常采样差异。
- **启动可用内存很关键**：镜像容量按启动时可用内存动态计算。实测可用内存 7.6 GiB 时镜像只有 5.5 GiB，速度明显偏低；运行 `preflight_ram.py`/启动脚本提示后先关程序可恢复满额 6.3 GiB。超过 6.8 GiB 镜像会因 16 GB 物理内存不足而卡死，请勿调高。
- **首次提示可能较慢**：PLE/ngram 表 20.3 GiB 在 SSD 上按需读取；实测 25K 冷提示约 15–17 秒（预填充延迟，不是解码速度）。
- **系统页缓存影响很大**：重启后第一次运行慢于后续运行；对比测试前应先预热。
- **512K 上下文**已配置且能启动，实测编码会话最长约 4 万 token。
- **服务只监听 `127.0.0.1`**，默认 API Key 为 `local`。

## 致谢与许可

- [Halcyon](https://github.com/Skyrayss/halcyon)：skyrayss 及贡献者，MIT 许可。
- [PolyStrata](https://github.com/simplexai-labs/PolyStrata)：VecSzn、Niko1221 及贡献者，MIT 许可。
- 网页聊天页面改编自 PolyStrata 标签 `v0.2.19-poly.1`（提交 `d1f711e11651ef1ff6824af33cf896534120bd17`），MIT 许可。
- KaTeX 为 MIT 许可，详见 `NOTICE.md`。
- 模型权重由原发布方单独分发，本仓库不改变其许可。

详情见 `LICENSE` 与 `NOTICE.md`。
