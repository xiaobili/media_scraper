<script setup lang="ts">
defineProps<{
  title?: string;
  testId?: string;
}>();
</script>

<template>
  <section class="rounded-xs border border-line bg-base-200" :data-testid="testId">
    <header class="flex items-center justify-between gap-3 border-b border-line px-4 py-2">
      <div class="flex min-w-0 items-center gap-3">
        <slot name="header">
          <h2
            v-if="title"
            class="truncate text-xs font-semibold uppercase tracking-[0.08em] text-muted"
          >
            {{ title }}
          </h2>
        </slot>
      </div>
      <div v-if="$slots.actions" class="flex shrink-0 items-center gap-2">
        <slot name="actions" />
      </div>
    </header>
    <div class="p-4">
      <slot />
    </div>
  </section>
</template>
