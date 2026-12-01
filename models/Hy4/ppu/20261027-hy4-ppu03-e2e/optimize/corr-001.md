# corr-001：恢复 Indexer ReLU 的 NaN 传播语义

当前状态：corr001受测修复作为op010基底保留，182历史不改。新op010另有本source185/198=93.43%正式gate通过，较182多3题但不证明因果改善；下一步matchedE2E baseline取correctedcorr001，不回退NaN缺陷oldsource。

以下起始计划与各次失败/成功记录按时间保留。

起始诊断事实（已由下方corr001修复与复验取代）：7case×2repeat证明old/new在NaN-only输入不符合nativeReLU，输出与Fmax反事实逐位相同；Inf*0/combined特殊值测试会掩盖该错误。原184/198是同协议既有正式分数，不因未集成原型失败改写，但不能据其宣称NaN域通用等价。细节/回执见[op010](op-010.md)。当时未修复，暂停新性能与晋级；下方plan038记录最终修复、复验与恢复。

下一步：读取实际安装triton.language maximum/PropagateNan API与PPU lowering；先将NaN-only、Inf0-only、combined、signed-zero-only、subnormal-only、极值/NaNweights等分别验证，避免特殊值相互掩盖。尚未观察的其他域不能补猜为失败或通过。针对原旧归约准备一个新不可变FGV stage，候选为显式NaN传播maximum（若版本/设备支持），保留BF16weights/product/sum屏障和nativeH32顺序；不做输入值CPU回读/NaN排除/误差放宽/SDK升级。源码属于FGV vendor，Plugin无数值kernel。

修复须原生非NaN逐位/NaN位置、输入不改、边界offset/fallback/报错/实际公开后端、编译IR/newinputgraph/标准benchmark；首失败保留并停止，不自动重试。新源码安装前完整patch/前后四树/回退/唯一stop/launch/manifest和SHA先存，精确停本任务8011API/worker/listener后才改私有树；minimum/all16rankgraph双replay及新适用完整精度gate，不能给新source套旧184 gate。完整198协议不改、不追分重跑；在正确性要求满足后才无profiler16K32K+4K守护复测，原历史收益不与新micro相加。

回退：隔离期间当前live保持原样；保留所有旧stage/失败证据。任何生产恢复也须精确源/实例核验和适用门禁，不自动重启或装未验证op010融合。最终四场景验收仍未完成，heartbeat保持ACTIVE继续修复，不要求人工恢复指令。

## stage001预存（未执行）

实际core.py提供maximum(...,propagate_nan=PropagateNan.NONE)，semantic.py中ALL调用create_maximumf、NONE调用create_maxnumf。只在新隔离副本将这一项设为ALL；尚不能从接口声明推设备/graph/数值通过。脚本`/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-stage-001.py` SHA`692c94e7aff836f8831d3e0512987554b88f29db00c182b8fd6253dd96716458`；执行命令与上传/回退已写state。有限值路径/屏障/guard保持；独立特殊值逐项检查首失败即停，不改live。

## 独立数值域首检查预存

新840文件stage仅改1文件，receiptSHA`e6ba33d840748d5794ecf9ca079c814d50e1311dde89a4f3e9d8adc22f3c9740`，候选SHA`b1833d2897cf6e8a651331225640a461b7acebfe084cfaaa31b542b2b543b182`。唯一corr001-check-001预冻结20个独立special各2dtype，有限值8shape/2dtype/normal+wide、旧2反例、8fallback/4非法与3shape各2freshinput graph。先两个普通case获取actual public B/C IR再special，首失败立即停止；后续未跑标notrun。当前无性能计时/模型请求/安装。
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/configs/corr001-check-001-contract.json` SHA`641b6bb457ba3a8936841746756afa13c8ab95163f88eeea89f3ef5ea86d1bfe`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-check-001-gpu.py` SHA`2e0d636a0d5c6681006c3a17562d59136981bd4a53bbf13d1dd24cce332e4e9f`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-check-001-host.py` SHA`e0c34ee68100c398f156d3d9251e39706f1abef0d67cfd8be96b97fcb59bd1ba`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-check-001-dispatch.py` SHA`6f39d1a851ebb55a476e79ce55d4d3007d9398e34289f3ae3b6def8937c45d7f`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-check-001-freeze-inputs.py` SHA`635ef66490e85cc6510d0563817f26b027c997b641bdca5d354e32436075bafd`

```sh
ssh PPU-03 'python3 -c '"'"'import pathlib,json,sys,hashlib,subprocess;R=pathlib.Path('"'"'"'"'"'"'"'"'/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e'"'"'"'"'"'"'"'"');files=json.load(sys.stdin)
for n,t in files.items():
 p=R/n;p.open('"'"'"'"'"'"'"'"'x'"'"'"'"'"'"'"'"').write(t);assert hashlib.sha256(p.read_bytes()).hexdigest()==hashlib.sha256(t.encode()).hexdigest();subprocess.run(['"'"'"'"'"'"'"'"'docker'"'"'"'"'"'"'"'"','"'"'"'"'"'"'"'"'cp'"'"'"'"'"'"'"'"',str(p),'"'"'"'"'"'"'"'"'hy4-opt-20261027-01:'"'"'"'"'"'"'"'"'+str(p)],check=True)
print('"'"'"'"'"'"'"'"'uploaded and verified'"'"'"'"'"'"'"'"',len(files))'"'"'' < /tmp/corr001-check-001-files.json
ssh PPU-03 'python3 /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-check-001-freeze-inputs.py'
ssh PPU-03 'python3 /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-check-001-dispatch.py'
```

18:43:40UTC唯一派发host2364460/start636086390，21inputsSHA70242a82c0edcf68ac8dd03cad021cb152e736c6e2031455270962d3671085f6，dispatchSHAe7603c6ff75f652fcf3824e001c681ea3ca28c3279ce8b8e769eff7aa0dcc0b3。首次观测仅started，未有结果；不重复派发。

## check001首失败与plan034

18个case和2actualIRpair通过：显式ALL实际编译为maximumf，NaN-only/weightNaN/Inf0等独立域通过。随后零scores×负weights得到全-0（0x80000000），native sum为+0（0x00000000），首失败停止，graph/剩余域/性能未跑。resultSHA`e4b614dd32f8f3ff240d410c6e768e797c04c4214019f1b9a686ae613ed5f3d5`，controllerfinishedSHA`2cd8622004542d3084f95b346e605684d479ee85da6ccc3fdc97d711d70ffe95`。stage001未安装，不重跑；原服务/gate/四树前后无变。

下一新stage002在NaN修复上加入native sum正零identity，保留H32顺序/BF16屏障；仅假设，须明确old/counterfactual对照和实际IR、独立域验证，不能放松零符号比较。stage脚本SHA`a1943496a8d33c62ea7470dec098dc163707cd03df9d472a45b8f59b799756d0`，命令`ssh PPU-03 docker exec hy4-opt-20261027-01 python -B /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-stage-002.py`，未执行。

## stage002/check002执行前

新840files/1changed stage002receiptSHA`4969652aa17239553e64cddbdb173082fc14ad8c875d305a0d4847fe2c518f39`，候选SHA`95d8156ff4cad858b11e88cc7ce2b0fae79863ffcea4333dde4d97e7ea22a743`。check002新label、源码已变；保留check001failed不重跑。先两次old+0反事实，再同一预冻独立域矩阵和graph；actualIR必须保留fadd0且BF16barriers/layout相同。不是阈值重跑/性能探索。
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/configs/corr001-check-002-contract.json` SHA`d0b062ed2ac23dfc08c777cf4adfbf84b67535e86b0f0cfc83552f9096e095a5`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-check-002-gpu.py` SHA`b15091053432a5e325317e2eeff02eeab8e61fa031642ddad7a6590706112da0`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-check-002-host.py` SHA`911164691d2569d6918e863b9e9c04567870d253efa3f8040a5067cb8f8baa1d`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-check-002-dispatch.py` SHA`c4449b45779e1b2b92a3d5f3c35f64e51c5b1fc5246c43417bc6443908e3c84f`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-check-002-freeze-inputs.py` SHA`ff765e65e7c728b895bf686eaec28834d5c94d0cd45c6d907d0ad84a1f0ffbc7`

```sh
ssh PPU-03 'python3 -c '"'"'import pathlib,json,sys,hashlib,subprocess;R=pathlib.Path('"'"'"'"'"'"'"'"'/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e'"'"'"'"'"'"'"'"');files=json.load(sys.stdin)
for n,t in files.items():
 p=R/n;p.open('"'"'"'"'"'"'"'"'x'"'"'"'"'"'"'"'"').write(t);assert hashlib.sha256(p.read_bytes()).hexdigest()==hashlib.sha256(t.encode()).hexdigest();subprocess.run(['"'"'"'"'"'"'"'"'docker'"'"'"'"'"'"'"'"','"'"'"'"'"'"'"'"'cp'"'"'"'"'"'"'"'"',str(p),'"'"'"'"'"'"'"'"'hy4-opt-20261027-01:'"'"'"'"'"'"'"'"'+str(p)],check=True)
print('"'"'"'"'"'"'"'"'uploaded and verified'"'"'"'"'"'"'"'"',len(files))'"'"'' < /tmp/corr001-check-002-files.json
ssh PPU-03 'python3 /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-check-002-freeze-inputs.py'
ssh PPU-03 'python3 /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-check-002-dispatch.py'
```

18:47:31UTC唯一check002派发host2440610/start636109504，23inputsSHA`cc8a2e95e233ace90a93029264f60f20c60c12d3c568767ab924c2b911fe3e9f`，dispatchSHA`c55bb99f70d1f1c81ec90ec7d692c212125b4a4abd5d0b6288d9129d0e56e3b2`；首次仅started，不重复派发。

## check002隔离修复通过，生产尚未修改

18:47:53UTC完成。显式PropagateNan.ALL保留NaN；原生H32tree后加正零identity恢复全负零归约语义。old/current公开kernel两重复实测-0，单操作old+0反事实与native+0逐位一致，解释旧API第二个定义域缺口。候选88项通过：2初始finite、20独立special×2dtype=40、8shape×2dtype×normal/wide=32、旧2反例、8执行前fallback、4非法metadata；非NaN逐位含零符号、NaN位置、输入未改。actualTTIRmaximumf和LLIR fadd0保留，BM4/H32layout与BF16屏障不变，2dtype均32regs/0spill。3graphshape各2次新输入/NaN局部+其余finite回放共6次通过，不是空图/旧输出。

result`/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-check-002-result.json` SHA`6d7b891e693f23307b479a19eaed739b2eccf56a2f33237dfa3a986855862fd4`；controllerfinishedSHA`155cd02f3e87827f81bad94e761ca3a2ef083824b58d9ef61bbdad1d53f82c27`。23输入及840文件stage前后SHA不变；精确host2440610/start636109504与client2441094已退出；原API/四树/nativegate/idle前后passed。check001负结果完整保留。

尚未执行：最终测试/benchmark/格式快照、原op010 failing QKBMM scores输入回归、生产布局完整链、新模型安装minimum/all16rankgraph/新完整198与同配置无profiler16K32K+4K回归。不把隔离pass称线上已修或所有业务等价，不套用旧184 gate。plan035以同一corr001推进，op010原型仍未安装/未测性能。

## 最终工程stage003预存

基于不可变stage002，新增独立special40项、原QK触发seed77101、旧2反例和两special图测试到标准test文件；原37项保留，共82项。vendor按现有black24.8/isort5.12/flake8 7.1规则格式化，所有函数AST与stage002相同。标准benchmark源码未改。尚未创建/验证stage003，不以stage002结果直接签不同源码通过。stage脚本SHA`2a066c0f20e37d6b9ec02b0db17241731b38e8335a945f2149eeea760901ec6e`；命令`ssh PPU-03 docker exec hy4-opt-20261027-01 python -B /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-stage-003.py`；新私有副本回退不改live。
- `src/flaggems_vllm/runtime/backend/_thead/ops/bf16_indexer_relu_weight_sum.py` SHA`dcd52db2644f5e14cb3c2cbc988d5df348fd4d71e7d0996147bbe0b9acc527e4`
- `tests/test_bf16_indexer_relu_weight_sum.py` SHA`ad153b87057d5cedd623929fa320ca9df4e30688141f56aacb544d75b4904c8f`

## engineering001执行前冻结

stage003840文件/2改动receiptSHA`b20cd5d89367ef9fa63ceafc2df13911a4f8efff97b0e88e1633bf1821347e01`。82标准测试（包含原QK触发）→4生产layout完整链/各2新输入graph/2actualIR→标准10rowbenchmark固定kernel5ms/20ms，单控制器串行无其他GPU工作；benchmark仅工程标准入口，不作模型收益。结果cwd独立results分phase，避免污染snapshot。CachedOp default.flagos真实reduce kernel命中，诊断进程strict policy不允许运行失败重试，线上policy不改。actual共享K/转置Q/BMMcachedkey128/32/32/G2/4warp/2stage先核验无autotune，DB前后SHA固定。首失败停止。
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/configs/corr001-engineering-001-contract.json` SHA`0c754cf65755abec29a7b31530054761c8de5e3effb98c2a530d97f7c55cbeea`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-engineering-001-gpu.py` SHA`f8bbe76b9c5e609db06cbbaf29452b4b100cd0dd08b0d8a4083d6c1f32badb91`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-engineering-001-host.py` SHA`655c635f0fd5f2b55f83422757e0a8d6e4887f3ebf46ddda3dbc3113677d5e05`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-engineering-001-dispatch.py` SHA`c5788950ce370745ea37621bb69e6ce3f475f451c5e5a0f1ccdbdfd03e254750`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-stage003-local-style-001.json` SHA`7563d5c38221c433812221032bfee30b65fbfefcea764e1d820d2e409bc5d5b4`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-engineering-001-freeze-inputs.py` SHA`eacdc2d66607edb7279cf6b687dfc5c129aa15c607fb31a5571d60c055aa8407`

```sh
ssh PPU-03 'python3 -c '"'"'import pathlib,json,sys,hashlib,subprocess;R=pathlib.Path('"'"'"'"'"'"'"'"'/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e'"'"'"'"'"'"'"'"');files=json.load(sys.stdin)
for n,t in files.items():
 p=R/n;p.open('"'"'"'"'"'"'"'"'x'"'"'"'"'"'"'"'"').write(t);assert hashlib.sha256(p.read_bytes()).hexdigest()==hashlib.sha256(t.encode()).hexdigest();subprocess.run(['"'"'"'"'"'"'"'"'docker'"'"'"'"'"'"'"'"','"'"'"'"'"'"'"'"'cp'"'"'"'"'"'"'"'"',str(p),'"'"'"'"'"'"'"'"'hy4-opt-20261027-01:'"'"'"'"'"'"'"'"'+str(p)],check=True)
print('"'"'"'"'"'"'"'"'uploaded and verified'"'"'"'"'"'"'"'"',len(files))'"'"'' < /tmp/corr001-engineering-001-files.json
ssh PPU-03 'python3 /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-engineering-001-freeze-inputs.py'
ssh PPU-03 'python3 /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-engineering-001-dispatch.py'
```

## 最终工程检查通过（尚未安装）

82标准tests全部passed（原QKBMM共享K/转置Q特殊触发NaN3个回归通过、独立域40项/旧反例/graph）；4完整生产layout链数值/因果TopK2048/唯一坐标与并列分数集合passed，各2freshinputgraph共8次，实际CachedOp reduce/TopK均default.flagos，修复reduce实际kernel命中。2dtype最终字节IR的maximumf/fadd0、BM4/H32/BF16屏障验证；标准benchmark10rows为原物化Torch基线，仅证明标准入口执行，不是旧op007/E2E收益或稳态准入。840文件snapshot与BMM DB前后不变，独立cwd未污染stage。
- standard-tests-result SHA`bb558db2ab3cd2f10fe279b2eb9636df08b2b10e4a0f34b0d30a1ada8457a99f`
- unit-result SHA`b381359db59eb088920a18bfa0f0ba383ef0665e70ad709997c4e017b418238d`
- benchmark-result SHA`f9e59593d50d0f99c4dd5cf3df695a5c89a89f8d485bf8811658885664f039b0`
- controller-finished SHA`c6da00eb7f7f01ef40500d8bc14fd37db54ad5424917c1fcbd5ce98433fd6d0c`

工程controller原3051682/start636293688结束。下一步CPU准备两文件完整before/candidate/diff/四tree回退，脚本SHA`32c5cea4a5ad0e8769dfd4c6d3ca55226c6d0e6fcd0e77d8e50d83bc74a9ca8b`；命令`ssh PPU-03 docker exec hy4-opt-20261027-01 python -B /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-production-prepare-001.py`，不修改live。源码切换、minimum、新完整198与无profiler回归尚未执行。

## 修复部署/新完整精度控制预存（未派发）

完整2文件before/candidate/diff与4repo回退`/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/patches/corr001-production-001/prepared.json` SHA`40e7ac9d657b4b8514a5ad466c0cada52308a97581b66e88f8989dc35b534e97`。FGV fd572…→a9b251ad0349cf65609298eb5d111c234e47473a5b6653ad47ba07395b76c2be，其余三树不变。不改live；单控制器先核验当前API1075947/start634515887/绑定gate/四树/idle/isolation，再准确stop、无worker/listener时切私有2文件、新起完整原配置、freshminimum/all16rankgraph双replay/HC3+公开fusiondispatch、实际evaluator与两nativeprovenance/preflight，恰好一次新完整198后原生issue/check。新source不能旧184 gate rebind。config仅eval_model/cache_root/run_id三label变，其余协议逐项不变；新精度得分/通过与184/183历史比较分开复盘，不提前称无精度影响。无并行性能/profile/探针。首失败终回执停止，不自动retry/rollback。

- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-repair-001-launch.sh` SHA`05bae62c5c817ea3620ace9c9799ec467abcb383237780126f0545a405b50e01`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-rollback-001-launch.sh` SHA`d036e5b70e23af487daa3c9292d25ec9b19b45204ed3f17c2b9baee456f7cde1`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-source-switch-001.py` SHA`75fbacc159b5fd2e0b4edab8bdddca080be8e0ad0dea84fbb215268c83479d88`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-repair-001-role.py` SHA`c68ddf0c00015b6910b92825364a1c0217aa01c218949106d3d573dbfff52c4d`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-repair-001-shape-probe.py` SHA`f0b55ac0c5d9cf1b2c31965e3904e736ab74d39609b00c5078099dbd4eb30a82`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-repair-001-cycle.py` SHA`b490654affeed843d9e5434bea2d22666c211610c5be2291799ca3827240db95`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-reference-001-controller.py` SHA`2345e2509560bf96e048bf35aeb1d2239b20402487ec2877d66bc3e114d2ca7d`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-reference-001-readiness.py` SHA`3d4c66651b75db36eb056f8f9145c0cd92a109919049ad581e0abd028fcead13`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/run-corr001-formal-reference-001.py` SHA`f22a0efe676712c6567744f2c745018f2b6daa6994fc286ca007150f9aed47a7`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-reference001-gate-001.py` SHA`7934a8f9842058c1c9fab63f1fa1b09f3494b982b5bbb440cdbce2a1fb076efa`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/configs/corr001-reference-formal-v1.json` SHA`f74400e3948d6950319833de6fafa2c45200538c2d93c788c16cd5a6571f5f1f`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-reference-001-dispatch.py` SHA`24c6c6243ddecbf90ccfdf7bedc1472e205ff55ce5f007ccf894f3e7244f1470`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-reference-001-freeze-inputs.py` SHA`d1a2dce1bc1b20b18ec2af36fcec20939b2dd4b2677399c59ca6d1febf33661f`

```sh
ssh PPU-03 'python3 -c '"'"'import pathlib,json,sys,hashlib,subprocess;R=pathlib.Path('"'"'"'"'"'"'"'"'/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e'"'"'"'"'"'"'"'"');files=json.load(sys.stdin);expected={'"'"'"'"'"'"'"'"'commands/corr001-repair-001-launch.sh'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'05bae62c5c817ea3620ace9c9799ec467abcb383237780126f0545a405b50e01'"'"'"'"'"'"'"'"', '"'"'"'"'"'"'"'"'commands/corr001-rollback-001-launch.sh'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'d036e5b70e23af487daa3c9292d25ec9b19b45204ed3f17c2b9baee456f7cde1'"'"'"'"'"'"'"'"', '"'"'"'"'"'"'"'"'commands/corr001-source-switch-001.py'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'75fbacc159b5fd2e0b4edab8bdddca080be8e0ad0dea84fbb215268c83479d88'"'"'"'"'"'"'"'"', '"'"'"'"'"'"'"'"'commands/corr001-repair-001-role.py'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'c68ddf0c00015b6910b92825364a1c0217aa01c218949106d3d573dbfff52c4d'"'"'"'"'"'"'"'"', '"'"'"'"'"'"'"'"'commands/corr001-repair-001-shape-probe.py'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'f0b55ac0c5d9cf1b2c31965e3904e736ab74d39609b00c5078099dbd4eb30a82'"'"'"'"'"'"'"'"', '"'"'"'"'"'"'"'"'commands/corr001-repair-001-cycle.py'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'b490654affeed843d9e5434bea2d22666c211610c5be2291799ca3827240db95'"'"'"'"'"'"'"'"', '"'"'"'"'"'"'"'"'commands/corr001-reference-001-controller.py'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'2345e2509560bf96e048bf35aeb1d2239b20402487ec2877d66bc3e114d2ca7d'"'"'"'"'"'"'"'"', '"'"'"'"'"'"'"'"'commands/corr001-reference-001-readiness.py'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'3d4c66651b75db36eb056f8f9145c0cd92a109919049ad581e0abd028fcead13'"'"'"'"'"'"'"'"', '"'"'"'"'"'"'"'"'commands/run-corr001-formal-reference-001.py'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'f22a0efe676712c6567744f2c745018f2b6daa6994fc286ca007150f9aed47a7'"'"'"'"'"'"'"'"', '"'"'"'"'"'"'"'"'commands/corr001-reference001-gate-001.py'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'7934a8f9842058c1c9fab63f1fa1b09f3494b982b5bbb440cdbce2a1fb076efa'"'"'"'"'"'"'"'"', '"'"'"'"'"'"'"'"'configs/corr001-reference-formal-v1.json'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'f74400e3948d6950319833de6fafa2c45200538c2d93c788c16cd5a6571f5f1f'"'"'"'"'"'"'"'"', '"'"'"'"'"'"'"'"'commands/corr001-reference-001-dispatch.py'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'24c6c6243ddecbf90ccfdf7bedc1472e205ff55ce5f007ccf894f3e7244f1470'"'"'"'"'"'"'"'"', '"'"'"'"'"'"'"'"'commands/corr001-reference-001-freeze-inputs.py'"'"'"'"'"'"'"'"': '"'"'"'"'"'"'"'"'d1a2dce1bc1b20b18ec2af36fcec20939b2dd4b2677399c59ca6d1febf33661f'"'"'"'"'"'"'"'"'}
for n,t in files.items():
 p=R/n;assert not p.exists(),str(p);assert hashlib.sha256(t.encode()).hexdigest()==expected[n]
for n,t in files.items():
 p=R/n;p.open('"'"'"'"'"'"'"'"'x'"'"'"'"'"'"'"'"').write(t);assert hashlib.sha256(p.read_bytes()).hexdigest()==expected[n];subprocess.run(['"'"'"'"'"'"'"'"'docker'"'"'"'"'"'"'"'"','"'"'"'"'"'"'"'"'cp'"'"'"'"'"'"'"'"',str(p),'"'"'"'"'"'"'"'"'hy4-opt-20261027-01:'"'"'"'"'"'"'"'"'+str(p)],check=True)
print('"'"'"'"'"'"'"'"'uploadedSHAverified'"'"'"'"'"'"'"'"',len(files))'"'"'' < /tmp/corr001-reference-001-files.json
ssh PPU-03 'python3 /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-reference-001-freeze-inputs.py'
ssh PPU-03 'python3 /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-reference-001-dispatch.py'
```

plan036：13新控制/配置文件已上传SHA/AST/bash-n/ruffF通过；48fixed inputs SHA`b582344acccf9d9c021672d2746fa7f8e7079bb2273d2b2deb11aeae6d4a4d1e`，activation同SHA。正式协议仅三标签差异，Skill formal-gate bundle已冻结。唯一新控制器corr001-reference-001准备完成，尚未派发，下一动作只执行预存dispatcher一次。当前服务尚未变，不能先写新minimum/full通过。

## 唯一控制器派发与真实切换

19:27:48.587838UTC单次派发host3242816/start636351222，dispatchSHA`bc9c68755fa035e6869cada16b7d57f4f9f1bd2289643a8bc1450338e6a09e9e`；48inputs b582344…未漂移、原controller仍alive。旧API1075947/start634515887及19进程19:28:01准确停止，stopSHA`da749fb50e43c1dfdf41ec3d7ed25bdf2c7c15ab05f4c733ed710803e32507b2`；两文件私有切换通过，source-switchSHA`2d458f351ce0ba1ce79a28149d51cc695be811c33715cb7134b2e5c26f1aa417`，FGV变a9b251ad0349cf65609298eb5d111c234e47473a5b6653ad47ba07395b76c2be，其余3树不变。新corr001-repair-001于19:28:58.506938开始启动，startSHA`4334138c5b18b7859a3d7102277fdd4cedc02bfac4bd2a99b6b9d56af67e5164`，12次plainbind、16卡各1MiB。

当前尚无新service/minimum完成/完整198启动/UUID/gate/分数，不把start当回归通过。原控制器顺序推进，启动常需8+min；不得因SSH/日志等待重启/重复派发或并行GPU。旧184gate不能套当前新源码，旧service不可当live。corr001最终工程检查通过，修复候选已切换到私有FGV并于19:28:58启动新实例；当前minimum/新完整198/gate尚待原唯一控制器执行，暂无新分数。旧API1075947已准确停止，旧184/198记录不变且不绑定新源码；性能晋级继续暂停。

## 新minimum通过与唯一完整198运行中（只读观察）

minimum19:37:37.355521 passed，controllerfinishedSHA`f8b5c6c1c1c3eebbc683017f73a4ac25700a8bc74377dcad41d2ae24e03b68ba`，cyclefinishedSHA`36a073ccdd38ec141c9fd760b84a32ba07bf7f8672f03dfbd6d720d6222126b4`。新serviceSHA`85fd4fedc41909270468ed4b223ec625266473e1633fa873a564aa3772ebde50`，runtimeSHA`b8a3aff88334bc6314bc5917f81ce1e11285d64f83153cf29d4b081953010594`；API1087331/start636358216/instance`e2d358d437edb270009f2739eba3dd92f2e101c4847909168a4cbc32cd01fc60`，新FGVa9b251…/其余三树与完整配置一致；freshsmoke/C8/两P4096D2/16rank2replay/HC3+fusion standarddispatch passed，在线是分发选择，隔离同字节证明真实kernel返回，不冒充逐rankpostkernel计时。

readiness两次nativeprovenance均078225f…同冻结协议与实际镜像/解释器/preflight passed，readinessSHA`c00e08a3a79d8012d613d6b7b9be8061e08807803765711d1db64e700edcc73e`。19:38:03.192218唯一新完整198启动，startedSHA`e3bbce82eb2ecb5febb69118e9ca5ee55403e795c033c939fa7a10373723429b`；nativeUUID`1dd00b7e2e174baca1bedd279972b8fc`，native-runSHA`0ee1cdc3112cb4ead5dcd8fe5b90ecb5067c63e360344f7d45b5931640dffcd4`，frozeninputsSHA`e8a2e1695ef2743e3590d8864033b4c82fee29bb9c1278d20f07655324d7a296`。动态6boundinputsSHA`19e6e7253d3b59bda52f6fb8a4d038c986864b7cc3b7dc912cc35263d44a5d6f`，固定48+bound6均未改。19:40:25 API标签真实20/198，未有formalfinished/run-record/gate/score；不能用dataset加载198/198称完成。19:41:10只读实际API完整cmdline/start/四tree再次匹配，瞬时64running/0waiting/preempt0，仅运行观察，不是性能/容量/精度结论。

corr001新实例minimum已19:37通过（16rank各双graph回放/实际四树与完整配置/HC3+fusion分发），原唯一控制器已19:38顺序启动新完整198。API1087331/start636358216，唯一UUID1dd00b7e2e174baca1bedd279972b8fc；19:40真实API进度20/198，无新分数/gate。48fixed+6bound未漂移，继续原控制器，性能晋级暂停。 不重启/重复最小回归/再派198或并行GPU工作；正常健康等待quiet，原184记录不变。

## 20:10–20:11健康进度观察

20:10:23.826453原API标签连续182→183→184/198，只是请求完成数，不是准确题数或分数；未有formalfinished/controllerfinished/run-record/gate。原controller3242816/start636351222 alive/stateS，48fixed+6bound均未改。20:11:15实际API1087331/start636358216/完整cmdline及4after树再次匹配，瞬时13running/0waiting/preempt0；该快照与进度时间不同，不推容量/性能/精度/失败。无新请求、重跑或服务源码改动；正常继续原唯一评测，quiet。

## 20:40只读进度

20:40:14.842633严格Requesting API标签192→193→194/198，未有formalfinished/controllerfinished/run-record/gate/score；不是精度结果。原controller3242816/start636351222 alive/stateS，48fixed+6bound未改。20:40:43实际API1087331/start636358216/cmdline与4after树再次匹配，瞬时3running/0waiting/preempt0；快照与进度时间不同，不推剩余请求数或容量/性能/精度/失败。继续原唯一评测，无新请求/探针/重启/源码变更，healthyquiet。

## 新完整分数与CPU逐题审查准备（21:10 UTC）

本次唯一完整评测已20:57:34完成，182/198=91.9192%，原生90%门禁通过，非低于阈值失败；相对旧184/198少2题，不能声称无aggregate下降。原始回执不重写。准备一次纯CPU审查两次既有产物/198输入、逐题正确性变动/响应哈希/健康摘要与当前身份，不发模型请求、不追分重跑、不自动回退已知有特殊域缺陷的旧源。

预存命令：`python3 /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-score-review-001.py`。180s预算/首错停止/零自动重试。文件SHA：

- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-score-review-001.py` SHA `dcb6494aba8b3924927086497ddffab429269baed4d5a6331bbaed86c3339fa9`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/configs/corr001-score-review-001-contract.json` SHA `26844d3737acbd676cdecfcd210b0ba0f60b6c50494ac5acfec16589766e2303`

## plan037：新模型scope通过与逐题差异复盘

20:57:34.261761本次唯一198 native完成；20:57:36.345110控制器完整结束，所有步骤rc0。新分数182/198=91.9192% >= 原90%阈值，原生issue/check通过。与旧184/198相比少2题、-1.0101个百分点；与op006183/198少1题。门禁通过、aggregate相同和全业务数值等价是三个不同结论，本次只能签门禁通过。原184与所有旧performance failed回执保留。控制器3242816已退出，不复活；当前API1087331/start636358216、新FGVa9b251…和其余三树匹配，新门禁绑定同一实例。

新gate：`/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-reference001-gate-001.json` SHA`2a1125ca82061f1bde1d36cd8ed280bddc380f00f887214fb4e599bf2c2e8e6f`；run-record SHA`e4470f51f8107c076f5aee5853225238586691a50dd18c3022f96a61de171891`；formalfinished SHA`9b84f91a9bf803d3856b8284a2251b874847dfd74d774b6acc7b5eda20bbd231`；gatefinished SHA`ad002d2caf236459d1fef6d744737e1d47755abfa1854c34beb31c4ba58762dc`；topfinished SHA`93203ad4953e5b61119e0268f53dd391d05c474425d8b70c6a8820ced0c07bcc`。

CPU审查`/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-score-review-001.json` SHA`33b4a265abf3067e700215bc13ce89b10fb77a7031aeec0a8b9ffa85d93443db`于2026-11-02T21:16:16.004776+00:00完成一次，零模型请求。两次198个doc/request/arguments/target/hash/filter逐项完全一致，effectiveconfig仅eval_model/cache_root/run_id三标签不同；运行依赖SHA不漂移。181题都对，3题由对转错（doc30/32/90），1题由错转对（doc129），13题都错；196/198响应正文不同。原始题目和响应仅留远端。旧/新均0timeout、0empty、1个final_answer_invalid及1个61440预算命中，这些是非门禁健康记录，不能改写182的正式通过。

对分差的因果归因仍未确认：相同seed、temperature0.9和C64不能证明跨源码/服务重启/动态batch的逐token确定性；196响应不同也不能单独证明随机性是原因。独立有限值逐位/NaN/零符号、实际IR与graph回归通过是反向证据，但不能代替全模型tensor取证。不给差分题专门改代码，不改采样/门槛、不追加198追分、不自动回退已知缺陷旧源。acc-nan-001在所测算子和新modelgate范围已修复；用户“无影响”条件尚不能说由aggregate满足。

下一步仅准备新的corr001-e2e001修复成本checkpoint：读取性能Skill、冻结新对称稳态/全部测量/吞吐与p99及漂移守护，16K/32K D128C8N8和4K D64C64N64为缩减scope，最终D1024C64N128未覆盖。任何临时旧源仅限成本对照，必须最后恢复修复源、freshminimum/all16rank两replay并以本新schema3门禁原生rebind；旧源缺陷不作为生产候选。当前尚无新性能合同/控制器，禁止声称已开始。新优化晋级保持hold，修复成本checkpoint属于必要复验而非叠加新优化。

## 修复成本checkpoint执行前冻结（corr001-e2e001）

模式checkpoint，C当前修复实例→B旧op007新实例→R旧op007新实例漂移→恢复修复新实例/minimum/原生schema4直接复用新182原schema3；无198重跑。旧源仅有限合成成本对照，不作有缺陷生产候选。P16384/32768 D128C8N8；P4096D64C64N64守护，均Mixed；TTFT/TPOT/ITL代理含网络、排队、调度/阶段干扰，非纯设备时间。相较最终D1024C64N128明显缩减且不测P1K，不能当最终验收。

固定每case/role4warm，末3total spread<=10%；全部3measure spread<=10%，B/R drift<=10%；600s/round、14400s/nativegroup、50400s/cycle。预冻结修复成本守护：total吞吐降幅<=10%，p99TTFT/TPOT/ITL/E2EL增幅<=10%，preemptdelta0。它只是成本screen，不代表可以无条件抹去旧小收益；成本和净收益实值必须复盘，原5%failed永远不改。单实例/role、Cfirst不作统计置信或持续容量结论。首数值/identity/minimum/nativeinvalid/timeout/unstable即停保存，零retry/自动rollback；成功测量后先恢复修复源，再比较成本，保证即使成本阈值failed也不留旧源。必要恢复失败另新label诊断接续未成步骤。

本地两个原生plan/两个comparison校验、AST/bash-n/ruffF已过。当前尚未上传/派发。精确远端命令：

`python3 /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-e2e001-freeze-inputs.py`
`python3 /mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-e2e001-dispatch.py`

文件SHA：

- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/configs/corr001-e2e001-longctx-plan-v1.json` SHA `638c28a40614c97bc317987bb920e9bd94fa6a3098d974458423bd84672c9f8b`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/configs/corr001-e2e001-longctx-comparison-v1.json` SHA `76110e935013eb8413af9647e2b5a5e280b6487c9074dd20d419cd111ae9aaff`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/configs/corr001-e2e001-4kguard-plan-v1.json` SHA `0b1a47b55f4f9a99655e8cbb3814e382bae062acee84e9b2adbe7b05ce0ff3fe`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/configs/corr001-e2e001-4kguard-comparison-v1.json` SHA `76110e935013eb8413af9647e2b5a5e280b6487c9074dd20d419cd111ae9aaff`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/configs/corr001-e2e001-contract.json` SHA `8ce82be0ea3cc0a6d8e114458a86d05fecae47aa5dc7f9d05d1a457c9fb08107`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-e2e001-controller.py` SHA `ddfb932f57217878cb44a43c5d1048fe9a6cd0b90e36139362aa98ab31d5440c`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-e2e001-shape.py` SHA `9a9cf38275f6d05438c3753da8783e65a7fc63adbe56a6689a6199f69f931589`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-e2e001-baseline-001-launch.sh` SHA `04fbb0d30317a52f3f187a8906fe3f9afeb9ed9d8ad22e9d798e2c948eabb032`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-e2e001-revert-001-launch.sh` SHA `e584ca975d7da269402ae648297b566ab2cec5d37ac8cc745ca15847404b1899`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-e2e001-restored-001-launch.sh` SHA `337803a664601487b2355e5fe8c115f34919f69c7917c49092c3f1a4b654c71e`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-e2e001-dispatch.py` SHA `bbf79a6d1f708370fe112674c12610e02dd63ce91d0561fde403f73c82557e3d`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-e2e001-freeze-inputs.py` SHA `b19eff36cd8d54eec56c00ee2b4870c8544023d28070c31335eea088d2e9ff2c`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-e2e001-input-shas-base.json` SHA `6670936972bb7ffa53c11efc345db46dc6dd741d2f4d9d14b48370047c612151`

13个新文件Host/容器SHA/AST/bash-n核验通过，原生plan/comparison和ruffF通过；55固定输入已冻结：`/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/commands/corr001-e2e001-input-shas.json` SHA`ee76a47e5676a9b0a692fcd0b0729b0112782882c907ba8734b5d129c5fe0e83`。下一步仅单次预存dispatcher，旧label不重放；尚未派发。

## 唯一修复成本checkpoint已派发

2026-11-02T21:45:20.715596UTC一次脱离SSH启动controller1813373/start637176435。dispatchSHA`dcdf59df36d3a9184112da7f11196f24670d0f074c30bd272437d74f69332b62`，startedSHA`5d1f2fb3d04fe35e578a9b3a0b8b451f60d15ea502e3e0ded1e7ad475d31615c`。55输入SHA`ee76a47e5676a9b0a692fcd0b0729b0112782882c907ba8734b5d129c5fe0e83`。两个原生preflight共21轮/9measure dry已通过；当前C复用刚评测修复API1087331/start636358216及其182新gate，没有重复minimum或198。C longctx于21:45:27.648056开始，measurestartedSHA`d8369cccff1700d699076994c55264a0a707198e5c340c11b5adeb77afc3a553`。21:46原控制器alive/S，55输入无漂移，无finished/比较结果；瞬时idle/preempt0仅观察，不能推阶段/容量/成本或错误。正常等待quiet，禁止重派旧label、并行GPU或新优化。

控制脚本SHA`ddfb932f57217878cb44a43c5d1048fe9a6cd0b90e36139362aa98ab31d5440c`，dispatcherSHA`bbf79a6d1f708370fe112674c12610e02dd63ce91d0561fde403f73c82557e3d`，contractSHA`8ce82be0ea3cc0a6d8e114458a86d05fecae47aa5dc7f9d05d1a457c9fb08107`。完整13文件SHA和精确命令在state本实验cost_checkpoint_preparation，不重新创建执行。

## 22:10–22:11正常成本回归进度

原controller1813373/start637176435 alive/S；55固定输入无漂移。C16K已4warm+全部3measure共7轮原生validation有效，各completed8/failed0/input131072/output1024。C32K首warm有效completed8/failed0/input262144/output1024，其余原序继续。尚无longctx groupfinished/run-record，4K/B/R/修复恢复及比较都仍pending，不把8轮valid当成本通过。全部8validation/raw路径、SHA和指标已存state同corr001 cost_checkpoint.native_completed_rounds，原始轮保留。16K三measure total token/s分别1554.060901378, 1554.456495998, 1555.595494570，只是当前C单边事实，不与旧历史异实例汇总计算修复成本。

16K首warm255.638s、32K首warm486.598s保留，均在600s预算；它们不是稳态目标或性能失败。固定4warm/末3spread门禁不改，不追加预热、不丢慢轮或重跑。22:11实际API1087331/start636358216完整cmdline、四after树和新182原生gate只读核验再次passed；瞬时idle/preempt0与轮次时间不同，不推容量/阶段/耗时原因。无新GPU/精度/源码服务动作，正常quiet继续原控制器。

## 22:40–22:41正常成本checkpoint观察

C longctx组已22:31:24.882316完整结束，14轮nativevalid/零失败、returncode0、preemptdelta0，原生checkpassed。run-recordSHA`5b88165ffa8b038533431813d18ed13619e9d7a90b701cd31a4bf14e7c50182e`，measurefinishedSHA`32de69b47a079569011dffc257b27bd3a3e5f51bfeafd08cda5ab00e9d62a670`，nativecheckSHA`6641cc755a4379b6b0680de03915379346e799931939c129a0b579e0a765c5d2`。16K/32K各固定4warm+全部3measure；当前修复C total token/s中位数1554.456495998/1420.866652207，仅单边C事实，B/R尚待，不和旧历史汇总算成本或新收益。p99和所有原始测量在远端原生check/case及state，同scope客户端代理含网络/排队/调度残余，不作纯设备阶段判断。

C4K组22:31:26.543677开始，startedSHA`47afdb4ed746d14fc6926c1b72bf3be8858e41ed7f5b2cca83e4b20e551e53cb`，截至22:40已有2个warm nativevalid，各64/64有效零失败，仍无groupfinished。全计16轮validation/raw/SHA已写state；B/R及修复恢复、两comparison/globalfinished均pending，旧label不重跑。22:41实际API1087331/start636358216/fullcmdline/四after树/新182原生gate再次核验passed；controller1813373/start637176435 alive/S，55输入无漂移。瞬时14running/50waiting/preempt0与计数时间不同，不作容量/阶段/失败推断；正常只读quiet，继续原控制器，不并行新GPU/198或改live。

## 23:10–23:11：C完成，原控制器进入B成本对照

C4K已22:52:05.905939 nativecomplete，7轮valid/0失败/rc0/preemptdelta0，run-recordSHA`000055f33768873655efd00417b4747f40451ef29585b6211f51b8f6fe0bd9f8`，measurefinishedSHA`3a82334707d638e81c61a4de4564bd0aa0459c2b38e00b41d30bdc02558706c3`/nativecheckSHA`59b7408cfcf064924fe77b35ff11c9f261a30c7c27306734b72dab061c71a9ba`。C三case累计21轮全部有效。C4K全部三measure total为2173.128871512/2173.516926794/2173.101750707 token/s，中位2173.128871512，仍是单边C事实，不与历史求净收益。

原控制器22:52:12.266280准确停止API1087331及捕获19进程、remaining空、保留容器，stopSHA`43429c59ebf55c9dbdac9bf3b8d582f6d7abd735ec93222850090ecac905a725`。22:52:15私有两文件恢复旧op007对照树，source-switchSHA`89dec450e35f6fa09cb1ff4d776dd722bfa03f660d3d0bb7cbe66d68c1d728c2`；该源已知NaN/负零缺陷，仅临时有限合成成本对照，非修复生产晋级。B22:53启动，23:01:47 freshminimum/fullconfig/四before树/all16rank两replay/HC3+fusion标准分发通过，minimumSHA`a7dbc77327f56a05098f2005dc510a569a131d9b3785e5bd318dd8630203d56f`。原生schema4直接从旧op007原schema3复用184/198，不是新模型评测；boundserviceSHA`02f68e9f0dea2a65f15353fcdf844de58230700a842f56e95a9bd5578e2f312e`，rebindruntimeSHA`6a7f0d79aab6c3eb87d743d8fd1a8e10a60738bbdad3e36555bfd1614fad79f4`，gateSHA`0bafa06b7ac043f904234cb4bf8ef2291f398320a86fb3fdc1bc11689dab9529`。

B longctx23:01:51.708128开始，截至23:10其16K4warm均8/8有效零失败，总25轮validation/raw/SHA均记state。23:11实际B API2523583/start637583442/instance`d38552327a1d802b5cc2d221c424d0dd11eb7afe24a6435372b68c6ce568801d`完整cmdline、四树和B184原生rebind再次核验passed，当前FGV是旧fd572…，修复a9b251…尚待末尾恢复。C的182原始模型分数不重写，也不绑给B旧源码；最后修复新实例必须从corr001原182schema3重新rebind，不能链式。原controller1813373/start637176435 alive/S，55输入无漂移；瞬时3running/5waiting/preempt0与轮次时间不同，不作性能/容量/阶段或失败推断。无新增动作，继续原串行B/R/修复恢复/两比较，正常quiet。

## 23:40–23:41健康进度：B longctx完成

B longctx已23:40:00.491617完整结束，14轮valid/零失败/rc0/preemptdelta0，run-recordSHA`a7dd89f382ba67a42f59acdb32e668cf6d281de13b4013fb5aa251b5a8d37706`，measurefinishedSHA`2e23a26f47e059460460a3d1ceb3fcace0ec0989dc24b767010353a250fdfcba`，nativecheckSHA`93fb07deced78488c491a470fdd8f4a4cd77b776eb9b6d9844c1ab43f9eacca6`。B16K全部3measure total token/s为1556.639039362/1557.097696643/1558.277752310，中位1557.097696643；B32K为1413.476530048/1413.882219428/1413.602841120，中位1413.602841120。固定4warm全部保留，不据此提前签修复成本：R漂移和原生两比较、末尾修复恢复尚未完成。

B4K于23:40:01.992322开始，startedSHA`3893187908d8c4aa9944c46d7f80de4d9cce822b6f57e08cafc73b79841dcea2`；23:40观察尚无该组完成轮回执。C21+B14共35轮validation/raw路径SHA和指标均写state，同一控制器继续。23:41:04实际B API2523583/start637583442/fullcmdline/四tree/原生B184rebind再次passed，仍旧fd572…仅成本reference；修复a9b251…末尾恢复pending，C API1087331已停，不当live。55输入无漂移/controller1813373 alive/S；瞬时idle/preempt0与轮计数时间不同，不推容量/阶段/成本/失败。无新增GPU/精度/服务源码动作，正常quiet等待原控制器。

## 2026-11-03 00:59–01:01：R末组进行中

本次只读观察实际时间为00:59:18/01:01:36（不使用heartbeat触发时间充当结果时间）。B4K已23:58:00.649228完整passed，7轮valid/rc0/preemptdelta0，run-recordSHA`52ba02dd33c07aa9727fe88c08de6a1de9abb571ed43f6ab36b8dc7bf19fbc76`，measurefinishedSHA`72c6e3884fb7980e7ccd5fcd8c45979dde04c49e0ff192eab619c56038416b72`，nativecheckSHA`65bee0411d8857ab31ff83333d3a062c576c3cd071702f1395661f5464d89c6d`。C/B各21轮全部有效。B4K全部3measure total中位2180.042880296 token/s，仅角色事实，未签成本比较。

原控制器23:58:06准确停止B API2523583/19进程/remaining空，stopSHA`8fb45b5219c7ae5b3d7f339b11dbc1eba277466b6b89ef0bc0fa5e1279c95b2c`。同旧source纯重启R，00:07:42 freshminimum/fullconfig/四before树/all16rank两replay/HC3+fusion分发通过，minimumSHA`169dda83eee2fdbb5b9bd3440eac44cf32ff787143f03dfeeddb1122cdc10b94`；schema4直接从旧op007184原schema3 rebind/checkpassed，不是新评测。R boundserviceSHA`88f894816676b749ee8762cddbcc3f137defebd0951ccae3337688f11e2f2ee0`，rebindruntimeSHA`ce6fe3bc9f8754b686c67df8093f9db4056de8bdcd5175ec88dcd1a72a9d1a56`，gateSHA`bff1e5fceb237300ed115326be5991479c3c692335b086d237ee2d080a4413ab`。

R longctx14轮已00:45:55.427428 nativepassed/rc0/preemptdelta0；run-recordSHA`d56f6083ac13cadcfde3177842ed1f034081c87d97173b9f48a35fe17cbe3177`，measurefinishedSHA`19b8c24548cb68fd0ce52155e1e4d3d53d084a7f4f60c0f31c516c8fc1d0cd6f`/nativecheckSHA`4a6b8d79b1e7e1abd412b79850a205bd3965d09f3a788f0d57489e50f99f04a6`。R16K/32K全部3measure total中位1556.201801669/1413.428312383 token/s，只保留角色事实，R4K/正式原生两比较及修复恢复仍pending。R4K00:45:56.920750开始，startedSHA`13e3b236addbb62455deb98234b8c18a2a7ccab97a8fc1dc4976ec31a8988967`；00:59观察4warm+1measure共5valid，各64/64有效零失败，合计61轮SHA/原始/指标全记state。

01:01:36实际R API2536321/start637978975/instance`80cd79788d5f4a3c1bb1cf28fcab7276c65cd2dc2a12f42c3b158c17a224bd39`完整cmdline、四树和R184原生gate再次核验matched；仍旧fd572…仅临时有限成本reference，已知NaN/负零缺陷不是生产候选。修复a9b251…末尾恢复/182原schema3直接rebind尚待原控制器，不说已恢复；B/C旧API均不当live。55输入无漂移，原controller1813373/start637176435 alive/S；瞬时idle/preempt0与轮计数时间不同不作容量/阶段/失败推断。无新增GPU/198/源码服务动作，正常quiet继续原唯一控制器，未发进度通知。

## 01:06：全部63轮有效，恢复修复实例启动中

R4K于01:03:54.205092完整nativepassed/rc0/preemptdelta0，7轮全部valid；run-recordSHA`23b6fb8a0e4fade2524be6a4ab63a3b7606ea56747fb993c089aa762841fe134`，measurefinishedSHA`5767b9e7a8dad8c2d764b3ab26b00a768a3eac9925fae4566281d6d6330594c9`，nativecheckSHA`16f69f2f29f4e53227b5db9b30ef9bc5d4abaa229f38e9746e850af799badae1`。R4K全部三measure total为2181.621986068/2183.281774093/2182.368464650 token/s，中位2182.368464650。C/B/R累计63轮valid、0请求失败，原始轮与SHA全保留；这尚非完整成本comparison通过。

原控制器01:03:59.547280准确停R API2536321及19进程、remaining空，stopSHA`586b5567a0dafcb2bdf1eb2f552cd4dc5fc72902d37768c77961bd35856ab9b4`；01:04:02.841596切回私有修复两文件，source-switchSHA`3c5db12cd76e5b99b0f111560487b7adf52675c484a017063954b9ae8465f73a`，四after树精确一致/FGVa9b251…；01:04:58.040673开始corr001-e2e001-restored-001，startSHA`038d98e658ec42a01e8b5e40ab85096a69c8a4dda97f5b9dbb59f4c8d1181970`、普通bind12次/all16卡各1MiB。只证明源切回与新launch，尚无新service/API身份/minimum/gate/rebind或两comparison，不猜PID、不重跑198。

01:06观察原controller1813373/start637176435 alive/S，55固定输入无漂移。服务尚未ready时metrics连接拒绝是当前启动阶段的观察，不是性能/正确性失败；正常ready常需8+min，不能因SSH/日志暂不增重启。C/B/R旧API都已停，恢复实例freshminimum/all16rank两replay及以corr001原182schema3直接rebind/check由原控制器后续串行负责。当前无新增动作，正常quiet等待完整恢复与原生两比较后才复盘/报告成本。


## plan038：修复成本完成与当前组合复盘（2026-11-03）

成本checkpoint于01:13:37.619881UTC结束，C/B/R共63轮原生有效、零失败/preemptdelta0，55冻结输入无漂移。修复实例01:13:34完成freshminimum/fullconfig/四after树/all16rank各两次graph replay/HC3+公开fusion分发，直接以corr001原182 schema3签发新schema4并check通过。01:35:34再次实际PID/start/cmdline/四树/门禁匹配；控制器已退出，不重派或重跑旧标签。

| 同配置缩减Mixed场景 | B旧op007 | C修复 | R旧op007 | C/B总吞吐变化 |
|---|---:|---:|---:|---:|
| P16K/D128/C8/N8 | 1557.097697 | 1554.456496 | 1556.201802 | −0.169623% |
| P32K/D128/C8/N8 | 1413.602841 | 1420.866652 | 1413.428312 | +0.513851% |
| P4K/D64/C64/N64 | 2180.042880 | 2173.128872 | 2182.368465 | −0.317150% |

单位token/s；固定每case每role四warm、末三稳态准入、全部三measure。两原生比较passed，四p99延迟最大回退约0.500%，稳态及B/R漂移均通过。旧缺陷源仅有限成本对照，最终已恢复修复源。本次为修复成本screen；单实例/role、Cfirst，没有统计置信或持续容量结论，TTFT/TPOT/ITL仍是Mixed代理。不能与旧op007收益相加，不能改旧≥5%failed；没有当前组合对op006或原anchor的直接累计比较，最终四场景D1024/C64/N128仍待验收。

决定：保留已证明的NaN/负零修复，基于有效90%门槛gate和小于1%的本次吞吐变化恢复有边界的新优化。182/198比旧184少2题的事实保留，原因未确认；这不是“aggregate未降”或全业务数值等价证明，也不另加隐形精度门槛或追分重跑198。

当前live为corr001-e2e001-restored-001，API2549076/start638374163，instance4d96a4e8e6fb66d45f47ff1ca5eb31a39d39756c9dd55354592fc47efbb3a35b。修复FGVa9b251…，其余Plugin/FG/vLLM不变，无profiler/完整配置保持。新schema4仅复用原182正式分数，不是新评测。

下一轮顺序：① op010在全新不可变stage002对QKBMM融合补显式NaN传播与native求和正零identity；先CPU核实实际公开路径、BMM128/32/32/G2/4warps/2stages与缓存IR/ABI，再冻结唯一新probe。非NaN逐位含零符号、NaN位置、seed77101/旧2反例/独立特殊域、BF16屏障/H32顺序、输入不改/fallback/error/实际公开kernel/IR和新输入graph先于性能。完整链必须sharedK/转置Q/因果TopK2048+生产坐标翻译；先预冻16K32K完整链≥5%降时/4K≤10%回退与对称稳态全部计时。当前仅CPU准备，未建新stage/合同/脚本或派发，未装融合。② 普通Triton epilogue layout作为对照；仅具体IR证据支持时考虑TLE-Lite extract/insert，先接口/编译/device/graph，不能凭族标签。③ framework Decode仅在可移除执行开销有证据时推进。op008慢替换、op009约1%与旧BM8等负例保留，不盲扫。

现68trace只作修复前定性先验，不能声称当前热点迁移或用活动累计推关键路径/CPUself/利用率。数值融合候选须独立工程、模型minimum/all16rankgraph及新源码适用完整198，再同配置无profiler E2E；未集成原型不提前跑198。首失败保存停止，无自动retry/rollback。SOP C4已核实PPU拒绝warp_specialize/TMAcopy/remote/distributedbarrier，不升级compiler/SDK/共享安装。下一次新op010首结果/失败或新正确性/身份问题触发复盘。

完成与恢复证据（远端原始JSON不复制）：

- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-e2e001-finished.json` SHA`84106fd5d76761802bc9fa805187bb249f81d592297414885b3e925c421b1760`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-e2e001-longctx-comparison.json` SHA`09c94d2e1ef848dda89ea77dc60e47fdaca052693d2212378bc47e6ad2de48d8`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-e2e001-4kguard-comparison.json` SHA`21d5b6e28625c74af6477a0969a2a3c6c20cf09a1a9971b0b9373c487b0ee912`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-e2e001-restored-001-minimum-finished.json` SHA`af32853e2d026d5f018d1554043b7cf820f339a1505023149dfa8558fd17e9d2`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-e2e001-restored-001-bound-service.json` SHA`132e8c7c65c03a6568b042a51899151b1a3be4ad8ccadb714404c3ff031b5c0b`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-e2e001-restored-001-accuracy-gate.json` SHA`0755a53f37e5f22a61b733237fd10db19f98ae3021a9183913db9730fbf6e9a5`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-e2e001-restored-001-rebind-runtime.json` SHA`33f63122619f2bf403b9cfbb203ae621dda3d66fe99537fd8ca9ca160567d9bc`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-e2e001-restored-001-rebind-evidence.json` SHA`90ecb6b20f8f4c97408d910653874ae2110c37da2d0cd29067c64502c27cfd90`
- `/mnt/nfs/users/jinghao/hy4/optimize/20261027-hy4-ppu03-e2e/manifests/corr001-e2e001-restore-finished.json` SHA`be2c1b87a4c559ba0bff532cc00f795dccd5f18e9a8a49eac0d16fa61691b799`

plan039后续：corr001继续作为当前模型已保留修复；op010新隔离融合已通过92检查/16IR/10新输入graph及完整数值链主项≥5%门槛，但未接入模型、未有新E2E/198。详见[op-010](op-010.md)，不混用原182 gate或旧收益。

plan040：op010最终FGV工程独立验证通过，转Plugin隔离接入准备；当前corr001服务/182gate未变，尚无op010模型收益或新评分。


plan041：op010不可变Plugin隔离stage001已创建（427源码文件/7变化），70标准tests于03:59:26UTC完整通过、零skip/失败，含22新dispatch、25模型metadata和23既有回归；同字节FGV844/Plugin427及8冻结输入不漂移。当前corr001服务/四树/182gate保持不变，未安装op010、无新模型分数或E2E。下一步真实staged Plugin业务入口的GPU数值/IR/新输入graph验证；当前CPU接线与metadata证明不能替代它。最终四场景/anchor累计未完成，heartbeat ACTIVE。


plan042：op010真实staged hy_v4模块/业务入口GPU接入于04:38:50UTC完整通过：75数值、2IRtriplets、5真实_select_topk_block单元和16次新输入graph（当前模型FP32weights），实际外层Torch matmul→FGbmm及CachedOp/default.flagos→公开FGV kernel均已证明。12inputs/两stage/DB不漂移，原host3183745/client2557488已退出，当前corr001服务/四树/182gate不变。尚未安装op010、无新完整模型分数或E2E；下一步先备耦合私有patch/四树/回退和全套新stop-launch/minimum/正式合同，完成前不停止当前API。最终四场景/anchor累计仍未完成，heartbeat ACTIVE。


2026-11-03T04:55:19.003606UTC，唯一CPU准备op010-production-preparation-001完成，Plugin7+FGV7共14文件before/candidate/diff与四repo身份/精确回退已保存，prepared.json SHA`ca0184e9cc8f044b6c880c424f2617903b209c46806133fa3cc4769f941b6205`；host终回执SHA`d2ed641622af16bd66667804066b8f35eb5c5cb635460156186060c5d1e174f3`，rc0。当前API2549076及live四树/182gate前后保持，零GPU/模型请求。预期candidate Plugin`c30ddc0618a51912bb63091a142a49314f2509816520a0977877ed719a8f3d05`、FGV`94f63a50c69f8d659f6331cfac63446bb1b8e25892e40448020f4169fe2d1430`仅payload预期值，尚未生效。新accurate stop/coupled source-switch/launch/minimum/一次完整198全套合同与控制脚本仍待完成，准备齐全前不停止当前API；不重跑已成功payload或GPU/标准测试。


plan043：op010最终FGV/Plugin隔离工程及真实模块GPU接入通过，14文件私有payload和16新控制/66固定输入已上传/原生CPU与source-dry通过。当前corrected corr001 API2549076/182gate和四树不变；准备单次新模型激活→freshminimum→原协议一次完整198→nativeissue/check，尚未安装或新评测，不沿用182旧gate。无新E2E，最终四场景/anchor累计仍待，heartbeat ACTIVE。


plan043最新2026-11-03T05:21:17.952990+00:00：唯一op010-reference-001/controller4024113/start639903975健康等待串行minimum。原corrected API2549076及19进程已准确停止/remaining空，14私有文件切换passed，实际Plugin c30ddc…/FGV94f63a…，新启动进程2558366/start639910984已观察；尚无service/minimum/readiness/full198/gate/新分数，不把start当通过。66固定输入无漂移；无并行GPU/重派/源码再改，等待原控制器，正常启动常8+min。182旧gate只保留历史corrected来源，不能给新source用。无新E2E，最终四场景/anchor累计仍未完成，heartbeat ACTIVE。


plan044：op010新模型minimum于05:29:42.325197UTC通过，freshsmoke3/C8/两不同P4096D2、完整配置/四after树、16rank原生graph各2replay与新fusion/旧reduce/HC3公开分发覆盖16worker全部通过。实际API2558366/start639910984/instance4ae3933b488717d83f50ab9c6df12386fe3d7ba16d187422710eb590ea928a78；原4024113/start639903975控制器串行进入正式readiness/一次新198，05:29:51观察尚无formalstarted/UUID/新分数/gate。66fixed+6bound无漂移。无新E2E，182旧gate不适用新源，最终四场景/anchor累计未完成，heartbeat ACTIVE。


plan044最新2026-11-03T05:32:46.994535+00:00：新op010模型minimum已05:29:42通过，真实API2558366/start639910984/instance4ae3933b488717d83f50ab9c6df12386fe3d7ba16d187422710eb590ea928a78；同新实例readiness/两nativeprovenance/实际evaluator与preflight通过，唯一新完整198于2026-11-03T05:30:06.802031+00:00开始，UUIDc29b003e53764248954ef3ad9a2b499e。严格Requesting API并发完成数21→22→23/198，仅请求数非答对题数；无formalfinished/新gate/分数。原controller4024113/start639903975和准确evaluator client持续alive，66fixed+6bound无漂移。继续原唯一评测，不重发/重启/并行GPU；无新E2E，最终矩阵/anchor累计未完成，heartbeat ACTIVE。


plan044最新2026-11-03T05:59:56.135075+00:00：原唯一op010-reference-001/controller4024113/start639903975与准确evaluator23083/start639965046均aliveS，严格Requesting API (concurrent)请求完成数179→180→181/198，只是请求数非答对题数；暂无formalfinished/controllerfinished/native-run-record/新gate/分数。66fixed+6bound无漂移，实际API2558366/start639910984完整cmdline/四树再次匹配。05:59:57瞬时16running/0waiting/preempt0不作剩余请求/性能/容量/精度推断。保持原唯一198，零新请求/源码服务动作，不重派/重启/并行GPU；正常安静等待，最终四场景/anchor累计未完成，heartbeat ACTIVE。


plan044最新2026-11-03T06:29:39.431639+00:00：原唯一op010-reference-001/controller4024113/start639903975与准确evaluator23083/start639965046均aliveS，严格Requesting API (concurrent)请求完成数193→194→195/198，只是请求数非答对题数；暂无formalfinished/controllerfinished/native-run-record/新gate/分数。66fixed+6bound无漂移，实际API2558366/start639910984完整cmdline/四树再次匹配。06:29:41瞬时2running/0waiting/preempt0不作剩余请求/性能/容量/精度推断。保持原唯一198，零新请求/源码服务动作，不重派/重启/并行GPU；正常安静等待，最终四场景/anchor累计未完成，heartbeat ACTIVE。


plan045：op010唯一新完整198于06:39:05.054045UTC完整结束，185/198=93.43%通过原90%门槛，新schema3 nativeissue/check与同实例freshcollect全部稳定字段通过。较correctedcorr001182多3题/旧184多1/op006183多2，单次分差不证明因果精度提升或全业务等价。原controller4024113/client23083均退出，06:59现场API2558366/start639910984/四树/66fixed+6bound再次匹配，源不改。下一步准备全新op010-e2e001同配置无profiler16K32K+4K checkpoint，baseline是correctedcorr001，不是NaN缺陷oldop007；尚无新E2E/累计收益或最终四场景验收，heartbeat ACTIVE。


plan046：新op010的GPQA185与ERQA252/400(63%)均已独立证据复核；ERQA旧postreview格式失败由唯一CPU002解决，不改182/184/历史score或5%failed。下一步correctedcorr001182只作新op010E2E基线，不能误把上游247ERQA算其新结果，不能与旧缩减/micro收益相加。


2026-11-04 plan047：用户已恢复接管，手工当前组合full长context结果复盘见op-010末节/state。其历史参照不构成这些单点的增益证明；原op007缩减收益及5%failed、corr001修复成本结论均不改。没有重跑、变源或服务操作。


2026-11-04 plan048：当前组合完整16K/32K D1024C64N128原生逐请求诊断已串行启动，详见op-010；本点历史收益/失败/修复成本不变，不将新观察相加。


2026-11-04 plan049：新op010完整16K诊断因KV99.9288%/新增1次preempt停止，32K未跑、无新吞吐；旧结果均保留。转fw-002原生watermark配置机制验证，详见op-010.md末和state，不重旧label。
