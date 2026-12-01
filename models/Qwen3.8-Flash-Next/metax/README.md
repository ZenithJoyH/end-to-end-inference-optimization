# Qwen3.8-Flash-Next / MetaX

本平台在本仓库的记录按 case 目录组织。

| case | 范围 | 状态 |
|---|---|---|
| [20261120-qwen38-mx118-noprefix-profile-01](20261120-qwen38-mx118-noprefix-profile-01/README.md) | mx-118、非 prefix cache、约 1 轮 profiling（热点算子与 shape） | diagnostic 完成 |
| [20261123-qwen38-mx60-qsa-prefill-opt-01](20261123-qwen38-mx60-qsa-prefill-opt-01/README.md) | mx-60、QSA prefill 优化：op-001 BLOCK_N=16（已保留）+ op-003 prefill warps=2 & MBT8192/seqs64（已保留，S1 output +114%/TTFT −52%、S3 TPOT −1.7%） | in_progress |

上游适配交付事实（只读）：/Users/baai/Documents/ChatGPT/新模型适配/models/Qwen3.8-Flash-Next/metax。
mx-60 现用镜像：harbor.baai.ac.cn/flagos-inner-models-release/metax-plugin32-qwen3.8-flash:202611231300。
参考文档：/Users/baai/Downloads/Qwen3.8 Flash Next 优化文档.md（同模型 vLLM 0.24 栈的已完成优化，差距分析见 case 内 refdoc-*）。
