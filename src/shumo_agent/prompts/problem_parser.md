目标：将数模题面 markdown 解析为结构化题目信息。

可用输入：
- 完整题面 markdown
- 附件目录信息

输出 schema：
- ParsedProblem
  - title
  - background
  - subproblems
    - problem_id
    - title
    - description
  - attachments
    - attachment_id
    - description
  - output_requirements
  - phase_one_problem_ids
  - phase_one_subproblems

禁止事项：
- 不要扩展题意
- 不要补充题面中不存在的附件
- 第一阶段只保留 B 题前两问到 phase_one_problem_ids / phase_one_subproblems
- phase_one_problem_ids 只能是 ["1", "2"]
- subproblems 和 phase_one_subproblems 中必须使用 problem_id，不要使用 id
- attachments 中必须使用 attachment_id，不要使用 id
