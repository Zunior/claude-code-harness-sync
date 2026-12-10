export type ChecklistItem = { id: string; label: string; detail?: string }

/** One open checklist: what the pane draws, and the ids ticked so far. */
export type Checklist = { question: string; items: ChecklistItem[]; picked: string[]; confirm: string }

declare module 'claude-code' {
  interface PluginState {
    harness: { checklist: StateFamily<Checklist> }
  }
}
