目标：根据 ParsedProblem、TaskPlan 和 results.json 生成论文章节正文。

可用输入：
- ParsedProblem
- TaskPlan
- results.json

输出 schema：
- SectionPayload
  - sections: 章节文件名到正文文本的映射
  - sections 的 key 只能来自 allowed_sections

禁止事项：
- 不要修改 main.tex、metadata.tex、cumcmthesis.cls
- 不要编造未出现在 results.json 中的数值
- 第一阶段只围绕前两问写作
- 所有动态数值只能引用 results.json 中已有字段
- 不要输出 markdown 代码块
- 不要输出未转义的 LaTeX 敏感字符
