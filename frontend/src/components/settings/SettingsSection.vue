<script setup lang="ts">
defineProps<{
  id: string;
  title: string;
  description?: string | undefined;
}>();
</script>

<template>
  <section
    :id="id"
    class="settings-section grid gap-3 rounded-xs border border-line bg-base-200 p-4"
    :data-testid="`settings-${id}`"
  >
    <header class="grid gap-1">
      <h2 class="text-lg font-semibold">{{ title }}</h2>
      <p v-if="description" class="max-w-[62ch] text-sm text-muted">{{ description }}</p>
    </header>
    <div class="grid gap-4">
      <slot />
    </div>
  </section>
</template>

