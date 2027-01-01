# 多用户队列调度智能体

[运行迭代结果 PDF](Results.pdf) · [完整研究报告](Report.pdf) · [期末汇报 PPT](Presentation.pptx)

**复现实验请下载并解压 [Full-project.zip](Full-project.zip)**。其中包括程序、实验数据、逐次决策轨迹、复现日志和详细说明。仓库首页同时提供可直接浏览的源码。

进入解压后的 queue-scheduling-agent 目录，使用 Python 3.12 运行以下命令。

```sh
python test_v4.py
python verify_v4.py
python reproduce_v4.py
python reproduce_staggered.py
```

V4每次派发以FIFO为基准，在队头附近最多4个动作中比较，使用三套耗时预测，
通过风险、均值与等待门槛后才允许局部调整；队头最多被越过两次。
三情景是敏感性检查，没有概率覆盖保证；预测门槛不能保证真实全程性能。

新增研究开发120次、独立主测试500次、负载扩展96次，总716次。
另有人工机制例子和其后设计的错峰空闲机制族：20新种子×3方法=60次探索性运行。
该机制族中V4尾风险平均降低约4.17%，但它是专门构造的低负载、较准估计条件，
不属于主研究，不代表任意负载都胜过FIFO；最大等待约增加0.2，计算开销更高。
机制族代码为run_staggered.py，全部生成规则和结果在v4_results/staggered中。
人工6请求例子由mechanism_example.py复现，不计入716或60次统计。
原V3研究880次与其代码哈希完整保留，不把重跑计作新增独立样本。
