// The five screens (BRD 7.1). Each becomes its own component when built.
export const SCREENS = [
  { id: "coverage", title: "Coverage", note: "Every interaction in the batch with its status (FR-049)." },
  { id: "review", title: "Interaction review", note: "Transcript, findings linked to turns, agent retrieval trails (FR-050, FR-051)." },
  { id: "exceptions", title: "Exception log", note: "Confirm, dismiss or escalate each draft exception (FR-039 to FR-043, FR-053)." },
  { id: "clusters", title: "Clusters", note: "Each cluster with its cause or not attributable, and the evidence examined (FR-052)." },
  { id: "coaching", title: "Coaching packets", note: "Team leader edits and approves each packet (FR-044 to FR-048)." },
] as const;
