# sdfblend

## 题面（可直接粘贴）

SDF 形状混合（并/交/差 + 平滑）。约束：并集为最小、交集为最大、差集为 max(a,-b)（≤1e-12）；平滑混合 k 增大时过渡带单调变宽且不改变零等值面位置（≤1e-6）；k=0 退化为硬运算（≤1e-12）；10 万次求值不超过 300 ms；非法混合半径可区分报错。 工作目录为仓库内的 sdfblend/。 验收：cd sdfblend && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd sdfblend && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
