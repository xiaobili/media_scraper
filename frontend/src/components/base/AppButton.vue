<script setup lang="ts">
type Variant = "primary" | "secondary" | "danger" | "ghost";

withDefaults(
  defineProps<{
    variant?: Variant;
    type?: "button" | "submit";
    disabled?: boolean;
    loading?: boolean;
  }>(),
  { variant: "secondary", type: "button", disabled: false, loading: false },
);

const variantClass: Record<Variant, string | undefined> = {
  primary: "btn-primary",
  secondary: undefined,
  danger: "btn-error",
  ghost: "btn-ghost",
};
</script>

<template>
  <button
    :type="type"
    class="btn btn-sm max-sm:min-h-11"
    :class="variantClass[variant]"
    :disabled="disabled || loading"
    :aria-busy="loading ? 'true' : undefined"
  >
    <span v-if="loading" class="loading loading-spinner loading-xs" aria-hidden="true" />
    <slot />
  </button>
</template>
