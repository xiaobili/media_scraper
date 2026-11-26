<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { normalizeError } from "@/api/normalize";
import { scanLibrary, type ScanRequest } from "@/api/tasks";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";
import Banner from "@/components/base/Banner.vue";
import Drawer from "@/components/base/Drawer.vue";
import Field from "@/components/base/Field.vue";
import SegmentedControl from "@/components/base/SegmentedControl.vue";
import type { Library } from "@/domain/library";
import type { Task } from "@/domain/task";
import { translateError } from "@/i18n/errors";
import { useToastStore } from "@/stores/toast";

const props = defineProps<{
  open: boolean;
  library: Library;
}>();

const emit = defineEmits<{
  "update:open": [value: boolean];
  started: [task: Task];
}>();

const { t } = useI18n();
const translate = (key: string): string => t(key);
const toast = useToastStore();

const mode = ref<string>("incremental");
const path = ref("");
const pathError = ref("");
const formError = ref("");
const submitting = ref(false);

const modeOptions = computed(() => [
  { value: "incremental", label: t("library.scanIncremental") },
  { value: "full", label: t("library.scanFull") },
  { value: "subpath", label: t("library.scanSubpath") },
]);

const modeHint = computed(() => {
  switch (mode.value) {
    case "full":
      return t("library.scanFullHint");
    case "subpath":
      return t("library.scanSubpathHint");
    default:
      return t("library.scanIncrementalHint");
  }
});

watch(
  () => [props.open, props.library.id] as const,
  ([open]) => {
    if (!open) return;
    mode.value = "incremental";
    path.value = "";
    pathError.value = "";
    formError.value = "";
    submitting.value = false;
  },
  { immediate: true },
);

function hasIllegalPathCharacters(value: string): boolean {
  return value.includes("..") || value.includes("\\") || value.includes("\0");
}

function validatePath(): boolean {
  const value = path.value.trim();
  if (!value) {
    pathError.value = t("validation.pathRequired");
    return false;
  }
  if (!value.startsWith("/")) {
    pathError.value = t("validation.pathAbsolute");
    return false;
  }
  if (hasIllegalPathCharacters(value)) {
    pathError.value = t("validation.pathIllegal");
    return false;
  }
  return true;
}

function payload(): ScanRequest {
  if (mode.value === "full") return { full: true };
  if (mode.value === "subpath") return { full: false, path: path.value.trim() };
  return { full: false };
}

async function onSubmit(): Promise<void> {
  if (submitting.value) return;
  pathError.value = "";
  formError.value = "";
  if (mode.value === "subpath" && !validatePath()) return;

  submitting.value = true;
  try {
    const created = await scanLibrary(props.library.id, payload());
    toast.push("success", t("library.scanStarted"));
    emit("started", created);
    emit("update:open", false);
  } catch (error) {
    const appError = normalizeError(error);
    formError.value =
      appError.message || translateError(translate, appError.code, appError.message);
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <Drawer
    :open="open"
    :title="t('library.scanTitle')"
    :description="t('library.scanDescription')"
    @update:open="emit('update:open', $event)"
  >
    <form class="scan-dialog" @submit.prevent="onSubmit">
      <p v-if="formError" class="scan-dialog__error" role="alert">{{ formError }}</p>

      <Banner tone="info">{{ t("library.scanDescription") }}</Banner>
      <Banner v-if="!library.effective_writable" tone="warning">
        {{ t("library.scanReadOnlyNote") }}
      </Banner>

      <div class="scan-dialog__mode">
        <p class="scan-dialog__label">{{ t("library.scanMode") }}</p>
        <SegmentedControl
          v-model="mode"
          data-testid="scan-mode"
          name="scan-mode"
          :options="modeOptions"
        />
        <p class="scan-dialog__hint">{{ modeHint }}</p>
      </div>

      <Field
        v-if="mode === 'subpath'"
        data-testid="scan-path"
        :label="t('library.scanPath')"
        :hint="t('library.scanSubpathHint')"
        :error="pathError"
        required
      >
        <template #default="{ id, describedBy, invalid }">
          <AppInput :id="id" v-model="path" mono :described-by="describedBy" :invalid="invalid" />
        </template>
      </Field>

      <footer class="scan-dialog__actions">
        <AppButton type="button" @click="emit('update:open', false)">
          {{ t("common.cancel") }}
        </AppButton>
        <AppButton type="submit" variant="primary" :loading="submitting">
          {{ t("library.scanStart") }}
        </AppButton>
      </footer>
    </form>
  </Drawer>
</template>

<style scoped>
.scan-dialog {
  display: grid;
  gap: var(--space-4);
}

.scan-dialog__mode {
  display: grid;
  gap: var(--space-2);
}

.scan-dialog__label {
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
}

.scan-dialog__hint {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.scan-dialog__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.scan-dialog__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-3);
  margin-top: var(--space-2);
}
</style>
