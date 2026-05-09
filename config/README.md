# 用户配置目录

`config/` 只放用户可改的运行档案，不放系统技能、系统提示词或历史赛题杂项。

- `user/`：默认运行档案。系统默认读取这里的四个文件。
- `example/`：示例运行档案。初始内容与 `user/` 保持一致，方便对照恢复。

用户通常只需要改：

- `config/user/model.yaml`：模型服务、模型名、接口地址和密钥环境变量。
- `config/user/runtime.yaml`：工作目录、技能路径、闭环轮数和初始提示词文件。
- `config/user/prompt.txt`：当前赛题的长周期任务提示词。
- `config/user/batch.json`：批处理段数、每段会话数、日志目录和 runtime 入口。

一键运行默认读取 `config/user/batch.json`：

```powershell
powershell -ExecutionPolicy Bypass -File .\system\batch\run-freeecode-batch.ps1
```
