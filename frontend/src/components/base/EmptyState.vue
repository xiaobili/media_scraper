<script setup lang="ts">
defineProps<{
  title: string;
  description?: string;
}>();
</script>

<template>
  <div
    class="empty-state grid justify-items-start gap-3 rounded-xs border border-line bg-base-200 p-6"
  >
    <h2 class="text-lg font-semibold">{{ title }}</h2>
    <p v-if="description" class="max-w-[52ch] text-sm text-muted">{{ description }}</p>
    <div v-if="$slots.default" class="pt-2">
      <slot />
    </div>
  </div>
</template>
