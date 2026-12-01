# 容器环境迁移：mx-104 → mx-125（GLM-5.3-Flash-W8A8）

日期：2026-11-20。状态：**完成并通过功能冒烟**。

## 1. 访问方式

mx-125 不在本机 `~/.ssh/config` / `inventory/hosts.yml`（bastion 无该机账号 UUID），实际路径：

```
本地 → ssh mx-104 → ssh -i /root/.ssh/id_ed25519 root@192.168.2.125
```

主机 `bm-zksg-wx-zone1-d-mc550-64g-2-125`，8×MetaX C550，mx-smi 2.3.1 / 驱动 3.8.1 / MACA 3.7.1.5，与 mx-104 一致；`/public-flash`（192.168.2.161:/zion0/nfsdir）与 `/data` 均已挂载。

## 2. 迁移方式与内容

- 基础镜像 125 本地已有同 digest：`harbor.baai.ac.cn/flagrelease-public/metax-plugin-0.32.0@sha256:1e73934aa791…`，因此**不迁移镜像**。
- 适配差异 = 容器可写层中 `/opt/*` 的改动（318 个文件，4 个 repo 的修改 + 新增）+ `/root/.flaggems`、`/root/.metax`、`/root/.flagdnn`、`/root/.triton` 缓存。
- 打包：`docker exec ... tar -C / -T /data/glm53-paths.txt | zstd -3` → 503 MB；经共享 NFS 放 `/public-flash/jinghao/glm5.3-flash/09-migration/glm53-adapt-20261120.tar.zst`（sha256 142d3c65…）。
- 125 上新建容器：`glm5.3-flash-w8a8`，配置复刻 104（privileged、`--network host`、`--ipc host`、`--shm-size 64g`、`--security-opt label=disable`、挂载 `/public-flash`/`/data`、设备 `/dev/dri` `/dev/mxcd`、entrypoint /bin/bash）。
- 解包进新容器后逐字节校验。

## 3. 一致性校验（104 vs 125，全部一致）

| repo | HEAD | dirty | git diff sha256 |
|---|---|---|---|
| vllm | 5df63a7203 | 0 | e3b0c442…（空） |
| vllm-plugin-FL | 154bded004 | 10 | c9810bbc… |
| FlagGems-vllm | b434eafb17 | 29 | 53a93c89… |
| FlagGems | 63d484c8cb | 67 | 557889a2… |

untracked 文件聚合 sha256 亦一致；`import vllm, vllm_fl, flag_gems, flaggems_vllm` 正常，`torch.cuda.device_count()=8`，模型路径与 `start-model.sh`（sha256 26ba4abb…）走同一 NFS。

## 4. 冒烟结果（125，TP8，`--performance` 关 prefix cache）

- 启动：`10-runs-125/launch-smoke.sh` → `10-runs-125/smoke-01-serve.log`；首次 `init engine` 837 s（新机首次编译，明显慢于 104 的 205 s），最终 `Application startup complete`，`/health=200`。
- 请求：I128/O16/C1/N1，**1/1 成功，无失败**，TTFT 112.9 s（新机首次请求编译，冷），TPOT 136.6 ms。
- 结论：迁移后的容器/服务可正常推理；冷启动与首请求时延属新机首次编译，不代表稳态。

## 5. 遗留与下一步

- 服务当前在 125 上运行（port 18080，8 卡占满）；若不再需要应显式停止并清理 orphan `VLLM::Worker_TP*`。
- 125 上首次编译产生的 `/tmp/torchinductor`、`~/.triton` 未从 104 迁移，后续重复启动会快很多；如需跨机复用可再同步 inductor 缓存。
- 后续 profiling / 优化实验建议固定在 125，并在实验记录中写明 host 变化（mx-104 → mx-125），不与 104 的端到端数字直接混比。
