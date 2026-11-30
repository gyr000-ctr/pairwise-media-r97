# oitresolve

## 题面（可直接粘贴）

顺序无关透明合成（加权混合 + 深度权重）。约束：结果与片元提交顺序无关（≤1e-12）；深度权重和为 1 且随深度单调（≤1e-9）；单层时结果等于该层按 alpha 合成（≤1e-12）；alpha 全 0 时输出全 0；100 万片元不超过 800 ms；非法 alpha 可区分报错。 工作目录为仓库内的 oitresolve/。 验收：cd oitresolve && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd oitresolve && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
