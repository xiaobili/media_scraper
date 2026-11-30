<script setup lang="ts">
import { computed, ref, watch } from "vue";

const props = withDefaults(
  defineProps<{
    src: string | null;
    alt: string;
    ratio?: "poster" | "wide";
    fallback: string;
  }>(),
  { ratio: "poster" },
);

const failed = ref(false);

watch(
  () => props.src,
  () => {
    failed.value = false;
  },
);

const showImage = computed(() => Boolean(props.src) && !failed.value);
</script>

<template>
  <div
    class="poster-frame relative flex-none overflow-hidden border border-line-strong bg-surface-3"
    :class="ratio === 'poster' ? 'aspect-[2/3]' : 'aspect-[16/9]'"
    :data-ratio="ratio"
  >
    <img
      v-if="showImage"
      :src="src ?? ''"
      :alt="alt"
      loading="lazy"
      decoding="async"
      class="block h-full w-full object-cover"
      @error="failed = true"
    />
    <div
      v-else
      class="poster-frame__fallback grid h-full w-full place-items-center font-display text-lg text-muted"
      data-testid="poster-fallback"
      role="img"
      :aria-label="alt"
      :title="alt"
    >
      {{ fallback }}
    </div>
  </div>
</template>
