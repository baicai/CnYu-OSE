# CnYu OSE 本机研究存储规范

- 唯一项目根 D:\code\CNYU-OSE，唯一主线 main。用户要求测试文件不得占C盘空间。
- 运行研究、下载、安装或构建前先 dot-source source/tools/Use-OSEStorage.ps1；模型新建于 D:\models\CnYu-OSE\<model>\<fixed-revision>，新下载缓存、TEMP/TMP/TMPDIR、venv和测试结果仅落正式项目忽略的 data/workspace。不得写入C盘用户缓存、系统临时目录或已安装产品。
- 允许原C盘已安装Octop运行时/模型只读复用；不能迁移、删除、安装依赖或产生bytecode。原D共享研究资产保留可复现引用，不盲搬、不重复拷贝。实际操作前确认绝对目标D盘、容量、无目录重定向，完成后清无用临时/重复归档。
- 不将原语音/转录、模型、运行时、.env或凭据加入Git；只保存必要代码、正式来源/哈希、去标识统计。当前是内部研究，不替换产品默认，不将小样本、隔离实验或保护提前停止冒称正式业务验收。
