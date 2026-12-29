# Halcyon Qwen4-35B 在 RTX 4070 Laptop (Windows) 上的部署

本仓库提供 **Qwen4-35B-A3B GSQ-RCO IQ3_XXS** 在 **Halcyon / PolyStrata** 上的 Windows 11 部署记录、源码补丁、调优后的运行配置、真实基准数据，以及本地化为中文的原版 PolyStrata 网页聊天界面。

- 本仓库**不包含模型权重**，下载清单见 `models/README.md`。
- 目标机器：RTX 4070 Laptop 8 GB（WDDM）、Ryzen 7 8845H、16 GB 内存、Windows 11。
- 上下文长度：**512K**，KV 缓存使用 NVFP4。
- 在真实长程编码代理会话（DeepSeek Harness）中实测：加权解码速度 **77.0 tok/s**，相比上一版配置的 65.5 tok/s 提升 **17.6%**。

## 实测结果

2026-12-30 使用仓库中 `config/halcyon-fixed.json` 的真实长任务记录：

| 指标 | 数值 |
|---|---:|
| 请求数 | 7 |
| 生成 token 总数 | 35,350 |
| 解码总耗时 | 459.1 s |
| **加权平均解码速度** | **77.0 tok/s** |
| 读取提示总耗时 | 47.5 s |
| 含读取提示的整体速度 | 69.8 tok/s |
| 单请求峰值 | 84.8 tok/s |
| 首条长推理请求 | 57.9 tok/s |

逐条请求数据与测试口径说明见 `docs/BENCHMARKS.md`。内置监控面板显示的 77 tok/s 是精确加权解码速度；聊天页面顶部的 81 tok/s 来自它自己的滑动窗口显示口径。

需要说明：这是 Windows 平台调优后的真实结果，并不宣称达到 100+ tok/s。Halcyon 上游参考成绩是在 Linux 下取得的，那里全部专家都能驻留在显存加锁页内存中，并且有 zram 提供交换余量。Windows 的 WDDM 把可用显存限制在约 6.9 GB，且没有 zram；差距来源和剩余瓶颈见 `docs/WINDOWS-NOTES.md`。

## 做了哪些优化

1. **随机 MTP 草稿 + 严格 Leviathan 拒绝采样**
   `STRATA_POLY_STOCHASTIC_MTP=1` 配合 `STRATA_POLY_LEVIATHAN=1`。输出分布与目标模型严格一致，不牺牲质量。
2. **改用上游自适应 MTP 窗口**
   移除了旧的 `STRATA_SPEC_FIXED` 与 `STRATA_POLY_MTP_CUM=0` 覆盖，交由 Halcyon 自适应门控决定草稿窗口，对长上下文请求提升明显。
3. **为长代理会话加入解码检查点**
   `--prompt-cache-every 2048`、`--prompt-cache 4`、`--park-checkpoints 2`，在工具调用之间能恢复更多对话前缀。
4. **训练并冻结专家 profile**
   `profiles/train1.prof` 配合 `STRATA_POLY_PROFILE_RO=1`，让专家放置跨轮保持稳定。
5. **针对 Windows 的内存配置**
   静态锁页专家镜像上限设为 5.7 GiB，`--prompt-batch 1024` 把更多显存留给专家池，`vision.elastic=true` 避免启动时预加载 CPU 视觉编码器，`STRATA_POLY_LOCK_STATIC=1` 规避上游后台锁线程在 Windows 上的死锁。
6. **原版 Strata 网页聊天界面，汉化为中文**
   完整的 PolyStrata v0.2.19 网页界面（本地会话列表、搜索、重命名、删除、编辑/回退/分支、回答中继续发送、KaTeX 公式、HTML/SVG 预览、模型加载/卸载、深色主题），挂载在 `/chat`。详见 `docs/WEB-UI.md`。

## 仓库结构

```text
config/
  halcyon-fixed.json            最终采用的运行配置（按自己机器修改路径）
patches/
  halcyon-engine-windows.patch  Windows 引擎修复补丁，基于 Skyrayss/halcyon 1416947
  halcyon-server-chat-route.patch  给 Halcyon 服务端增加 /chat 路由
web-overlay/
  terminal/serve/web/           原版 PolyStrata 聊天界面资源，扁平化为 web/stc-*
scripts/
  start-halcyon.cmd             Windows 启动脚本
  open_chat_when_ready.py       服务就绪后自动打开 /chat
bench/
  direct_bench.py               直连引擎 stdin/stdout 基准工具
  bench_long_agent.py           长上下文编码代理基准
  server_long_test.py           服务端多轮 HTTP 测试
  results/                      三组关键基准的原始结果 JSON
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
5. 双击 `start-halcyon.cmd`。
6. 打开 `http://127.0.0.1:8081/chat` 使用中文聊天界面，`http://127.0.0.1:8081/` 是英文监控面板。

完整命令和编码工具接入方式见 `docs/SETUP.md`。

## 注意事项

- **输出质量**：随机草稿由 Leviathan 精确拒绝采样兜底，输出严格服从目标模型分布；模型权重未做任何修改或重新量化。
- **首次提示可能较慢**：PLE/ngram 表共 20.3 GiB，存放在 SSD 上按需读取。实测 4.3 万 token 冷提示耗时 104 秒，其中 64 秒在等待 34.1 万次 PLE 随机读盘。这属于预填充延迟，不是解码速度。
- **系统页缓存影响很大**：重启后第一次运行明显慢于后续运行，因为 Windows 页缓存需要预热；对比测试前应先预热。
- **512K 上下文**已配置且能在本机启动，不过实测编码会话最长用到约 4 万 token 上下文。
- **服务只监听 `127.0.0.1`**，默认 API Key 为 `local`。

## 致谢与许可

- [Halcyon](https://github.com/Skyrayss/halcyon)：skyrayss 及贡献者，MIT 许可。
- [PolyStrata](https://github.com/simplexai-labs/PolyStrata)：VecSzn、Niko1221 及贡献者，MIT 许可。
- 网页聊天页面改编自 PolyStrata 标签 `v0.2.19-poly.1`（提交 `d1f711e11651ef1ff6824af33cf896534120bd17`），MIT 许可。
- KaTeX 为 MIT 许可，详见 `NOTICE.md`。
- 模型权重由原发布方单独分发，本仓库不改变其许可。

详情见 `LICENSE` 与 `NOTICE.md`。
