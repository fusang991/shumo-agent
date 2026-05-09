目标：根据 ParsedProblem 为第一阶段生成前两问的求解计划。

可用输入：
- ParsedProblem
- 附件目录文件名

输出 schema：
- TaskPlan
  - objective
  - solver_strategy
  - covered_problem_ids
  - method_by_problem
  - input_files
  - steps
    - order
    - description
    - inputs
    - outputs
  - expected_outputs

禁止事项：
- 不要规划问题 3
- 不要引入外部数据源
- 步骤必须明确输入与输出
- solver_strategy 必须固定为 baseline_sic_joint_n_d_hybrid_period
- covered_problem_ids 只能包含 1 和 2
- input_files 不得包含 附件3.xlsx 或 附件4.xlsx
