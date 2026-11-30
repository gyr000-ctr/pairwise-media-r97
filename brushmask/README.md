# brushmask

## 题面（可直接粘贴）

笔刷遮罩（印章叠加 + 软边累积）。约束：多次印章按最大或相加模式累积且结果与解析式 ≤1e-12；软边权重和为 1（≤1e-12）且边缘连续（相邻差有上界）；空印章集合时遮罩全 0；遮罩值钳制到 [0,1]；100 万像素不超过 700 ms；非法半径可区分报错。 工作目录为仓库内的 brushmask/。 验收：cd brushmask && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd brushmask && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
