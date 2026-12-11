# 三维评测各抓什么错

**Q：** faithfulness / answer_relevance / context_precision 三个指标，分别能发现什么问题？

**A：**

| 指标低 | 说明什么 | 修哪里 |
|---|---|---|
| faithfulness | 答案里的结论找不到依据（编造、过度推断）| prompt 约束、引用校验、拒答 |
| answer_relevance | 答非所问、只答一半 | prompt、问题改写、上下文组织 |
| context_precision | 检索回来的片段很多不相关（噪声）| 分块、k 值、重排、阈值 |

**必须一起看：**
- 只测 faithfulness → 漏掉"没答到点上"
- 只测 relevance → 漏掉"答得对但没依据"

**实测（6 题）：** 5.00 / 5.00 / 2.00 —— 前两个满分但 precision 只有 2，
说明"答得对"是靠那 1 段相关材料撑起来的，检索本身有冗余。

**一句话：** 三个指标照的是三个不同的病灶。
