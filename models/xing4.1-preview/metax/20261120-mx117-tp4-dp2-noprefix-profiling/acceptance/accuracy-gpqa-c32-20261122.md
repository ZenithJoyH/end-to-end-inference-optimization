# GPQA Diamond full 198 / C32 精度评测（非正式 gate）

- 状态：scored_not_gated
- 模型：xing4.1-preview
- 服务：Xing4.1-Preview-opt，TP4×DP2×EP8，FULL_DECODE_ONLY，prefix cache 开启
- 评测镜像：harbor.baai.ac.cn/flageval/flageval-llmeval:v1（image ID 1396e5d63553，digest sha256:1396e5d63553530425db81ebf9a724aa98dc2e11aaf2e677c908f991a9cb7ce3）

## 采样与执行参数

- task：gpqa_diamond_generative_cot
- 题目：完整 198 题，limit=0
- 并发：32
- temperature=1.0
- top_p=0.95
- repetition_penalty=1.05
- max_gen_toks=30000
- apply_chat_template=true；该 checkpoint 的 chat template 在未显式传 enable_thinking 时默认开启 thinking（模板条件为 `enable_thinking is not defined or enable_thinking`），因此本轮为 enable_thinking=true
- seed=42，offline=true，数据集 Idavidrein/gpqa / gpqa_diamond / train
- 生成参数实际出现在 lm-eval 的 gen_kwargs 与 sample arguments 中

## 结果

| 指标 | 数值 | stderr |
|---|---:|---:|
| exact_match,strict-match | **0.6767676767676768（67.68%）** | 0.03332 |
| exact_match,flexible-extract | 0.3080808080808081（30.81%） | 0.03289 |

- 198/198 题完成，0 failed request，0 timeout
- samples 行数 396（strict/flexible 两个 filter），唯一 doc_id 198
- 输出健康：0 条空回复；396 行中 318 行包含 `The best answer is`，282 行能提取到 A/B/C/D 结论；平均字符数 24,507，最大 148,374。约 39 道题（78 行）没有形成可提取的最终结论，主要与 30,000 token 生成上限下的长 thinking 截断/格式有关，作为诊断观察记录，不改变 strict-match 分数。



## 提取失败/提取错误诊断

strict-match 计 134/198 = 67.68%。对 198 份原始回复按“最终答案”重新分类：

- strict 判对：134
- strict 判错、但回复里有正确最终答案：3（另有 1 份为“not identifiable”）
- strict 判错、且最终答案本身选错：25
- 没有形成可提取最终答案：36

确认属于**格式/提取失败**的代表题：

| doc_id | gold | strict 提取 | 实际回复结尾 | 问题 |
|---:|---|---|---|---|
| 78 | B | D | `## Answer **(B)**` | strict 只认 `The best answer is (X)`，不认 heading/bold |
| 91 | B | [invalid] | `# Answer A.` | 结论格式不匹配 strict 正则 |
| 143 | C | [invalid] | `Final Answer: C`（正文较乱） | 结论在末尾但 strict 未命中 |
| 175 | A | [invalid] | `The best answer is A`（无句号） | strict 正则要求带句点/括号格式 |

把这 4 道按最终答案修正后，strict 约为 **138/198 = 69.70%**；仍低于当前 strict 结果的主要原因是 25 道模型确实选错，以及 36 道没有形成最终结论。

36 道“无最终结论”里，约 15–20 道是重复/多语言乱码退化（例如 doc 44/48/49/51/52/64/86/98/110/113/125/126/132/139/141），其余多为长 thinking 在 30,000 token 上限处截断、尚未写出最终答案。

flexible-extract 的 30.81% 不能当作模型能力：该 filter 会从 thinking 正文里抓第一个孤立字母，因此大量误提取（例如把 `(B)` 抓成 `(O)`、`(T)`）。当前应以 strict-match 为主要参考。

## 判定边界

- 本轮没有在运行前冻结正式 threshold，也未通过 `formal_accuracy.py` 的 service manifest / image_lineage=verified / mount_parity=passed / acceptance gate 流程，因此**不能声明正式精度 gate 通过或失败**，只能声明完整 198 题实测分数。
- 评测服务使用源适配容器中的安装态 op-005；prefix cache 明确开启；服务已在评测后停止，八卡回到 859 MiB。
- 若后续要签发正式 gate，需要先按项目契约建立独立优化容器、完成镜像/挂载门禁，再冻结 threshold 并重跑或按 rebind 规则处理。

## 证据

运行根：`/public-flash/jinghao/xing4.1-preview/08-eval/`

| 文件 | SHA-256 |
|---|---|
| config `llm_config_gpqa_c32.json` | 0e92016d995088e0b039445c5b85c474f9e763547db8c71fd7bf423be64943e6 |
| effective_config.json | 0e92016d995088e0b039445c5b85c474f9e763547db8c71fd7bf423be64943e6 |
| results_2026-11-22T04-48-12.616063.json | 33104a851035cab091741d36febd016b8e0faf2cca699b9e69ad5b3b87be7f11 |
| samples_gpqa_diamond_generative_cot_2026-11-22T04-48-12.616063.jsonl | 22a5e27e8b86b427af34351348555f45c84b84f894197bdb08ae412c7499ac4b |
| service-acc.log | e052bdf2e30a207a315a8206b2ce0f78960b9530169bba45fbecd647d6b75c76 |

results/samples 路径：
`/public-flash/jinghao/xing4.1-preview/08-eval/outputs/Xing4.1-Preview-opt-gpqa-c32/gpqa-c32-op005-20261122-01/gpqa_diamond_generative_cot/Xing4.1-Preview-opt/`