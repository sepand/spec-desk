# Conversations use each person's own Claude Code

The app needs a coding agent for conversations and read-backs, and must not hold AI keys. So it starts the Claude Code that is installed on the person's computer, without tools, in an empty folder, and asks for an answer in a fixed format. The empty folder matters: started inside a project, Claude Code would load that project's hooks, MCP servers and CLAUDE.md, and a read-back would then see more than the agreed words.
