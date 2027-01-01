# One core for the page and MCP

The web page and the MCP server must never disagree about what is approved or clear. So every rule lives in one core package, and both are thin layers on top of it. The MCP layer has no function that approves, agrees, settles or writes to Jira, instead of having one that refuses.
