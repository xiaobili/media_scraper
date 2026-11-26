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
  <div class="poster-frame" :data-ratio="ratio">
    <img
      v-if="showImage"
      :src="src ?? ''"
      :alt="alt"
      loading="lazy"
      decoding="async"
      @error="failed = true"
    />
    <div
      v-else
      class="poster-frame__fallback"
      data-testid="poster-fallback"
      role="img"
      :aria-label="alt"
      :title="alt"
    >
      {{ fallback }}
    </div>
  </div>
</template>

<style scoped>
.poster-frame {
  position: relative;
  flex: 0 0 auto;
  overflow: hidden;
  border: 1px solid var(--line-strong);
  background: var(--surface-3);
}

.poster-frame[data-ratio="poster"] {
  aspect-ratio: 2 / 3;
}

.poster-frame[data-ratio="wide"] {
  aspect-ratio: 16 / 9;
}

.poster-frame img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.poster-frame__fallback {
  display: grid;
  width: 100%;
  height: 100%;
  place-items: center;
  color: var(--text-muted);
  font-family: var(--font-display);
  font-size: var(--text-lg);
}
</style>
