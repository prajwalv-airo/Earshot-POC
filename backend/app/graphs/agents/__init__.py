"""AG-01 to AG-03. Each is a tool-calling loop that decides what to fetch and ends by calling a
submit tool with a typed result. Every retrieval is recorded (NFR-005), each agent can be
switched off alone (NFR-006), and a run that cannot finish marks its findings not assessed
(NFR-011). Trajectories are pinned in data/replay for the demo (NFR-002)."""
