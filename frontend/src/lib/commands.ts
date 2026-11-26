export type CommandGroup = "go" | "libraries" | "actions";

export interface CommandItem {
  id: string;
  label: string;
  group: CommandGroup;
  hint?: string;
  keywords?: string[];
  run: () => void | Promise<unknown>;
}

export function commandGroupLabelKey(group: CommandGroup): string {
  return `command.groups.${group}`;
}

export function filterCommands(items: CommandItem[], query: string): CommandItem[] {
  const needle = query.trim().toLocaleLowerCase("zh-CN");
  if (!needle) return items;
  return items.filter((item) =>
    [item.label, item.hint ?? "", ...(item.keywords ?? [])]
      .join(" ")
      .toLocaleLowerCase("zh-CN")
      .includes(needle),
  );
}
