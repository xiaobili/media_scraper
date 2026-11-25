<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { normalizeError } from "@/api/normalize";
import { preflightSource, type Preflight } from "@/api/sources";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";
import CapabilityChips from "@/components/base/CapabilityChips.vue";
import Drawer from "@/components/base/Drawer.vue";
import Field from "@/components/base/Field.vue";
import StatusBadge from "@/components/base/StatusBadge.vue";
import type { Source } from "@/domain/source";
import { formatDateTime } from "@/lib/format";
import { translateError } from "@/i18n/errors";

const props = defineProps<{
  open: boolean;
  source: Source;
  libraryRoots: string[];
}>();

const emit = defineEmits<{
  "update:open": [value: boolean];
  preflighted: [result: Preflight];
}>();

const { t } = useI18n();
const translate = (key: string): string => t(key);

const path = ref("");
const pathError = ref("");
const formError = ref("");
const submitting = ref(false);
const result = ref<Preflight | null>(null);

function defaultPath(): string {
  return props.source.type === "local" ? (props.source.base_path ?? "") : "/";
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      path.value = defaultPath();
      pathError.value = "";
      formError.value = "";
      result.value = null;
    }
  },
  { immediate: true },
);

const writable = computed(() => result.value?.writable ?? false);
const checkedAt = computed(() => result.value?.capabilities.checked_at_ms ?? null);

function close(): void {
  emit("update:open", false);
}

async function onSubmit(): Promise<void> {
  if (submitting.value) return;
  pathError.value = "";
  formError.value = "";

  if (!path.value) {
    pathError.value = t("validation.pathRequired");
    return;
  }
  if (!path.value.startsWith("/")) {
    pathError.value = t("validation.pathAbsolute");
    return;
  }

  submitting.value = true;
  try {
    const output = await preflightSource(props.source.id, path.value);
    result.value = output;
    emit("preflighted", output);
  } catch (error) {
    const appError = normalizeError(error);
    if (appError.code === 40001 && appError.message.includes("预检路径")) {
      pathError.value = appError.message;
    } else {
      formError.value = translateError(translate, appError.code, appError.message);
    }
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <Drawer
    :open="open"
    :title="t('source.preflightTitle')"
    :description="t('source.preflightHint')"
    @update:open="emit('update:open', $event)"
  >
    <form class="preflight" @submit.prevent="onSubmit">
      <p v-if="formError" class="preflight__error" role="alert">{{ formError }}</p>

      <Field
        id="preflight-path"
        :label="t('source.preflightPath')"
        :hint="t('source.preflightHint')"
        :error="pathError"
        required
      >
        <template #default="{ id, describedBy, invalid }">
          <AppInput
            :id="id"
            v-model="path"
            data-testid="preflight-path"
            mono
            list="preflight-roots"
            :described-by="describedBy"
            :invalid="invalid"
          />
        </template>
      </Field>
      <datalist id="preflight-roots">
        <option v-for="root in libraryRoots" :key="root" :value="root" />
      </datalist>

      <div v-if="result" class="preflight__result">
        <StatusBadge
          :tone="writable ? 'success' : 'warning'"
          :label="writable ? t('common.writable') : t('common.readOnly')"
        />
        <p class="preflight__message">{{ result.message }}</p>
        <CapabilityChips :capabilities="result.capabilities" />
        <p class="preflight__meta">
          {{ t("source.driver") }}: {{ result.capabilities.driver }}
          <template v-if="checkedAt !== null">
            · {{ t("source.lastChecked") }}: {{ formatDateTime(checkedAt) }}
          </template>
        </p>
      </div>

      <div class="preflight__actions">
        <AppButton type="button" @click="close">{{ t("common.cancel") }}</AppButton>
        <AppButton type="submit" variant="primary" :loading="submitting">
          {{ t("source.preflightRun") }}
        </AppButton>
      </div>
    </form>
  </Drawer>
</template>

<style scoped>
.preflight {
  display: grid;
  gap: var(--space-4);
}

.preflight__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.preflight__result {
  display: grid;
  gap: var(--space-2);
  padding: var(--space-4);
  border: 1px solid var(--line);
  background: var(--surface-1);
}

.preflight__message {
  font-size: var(--text-sm);
}

.preflight__meta {
  color: var(--text-faint);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
}

.preflight__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-3);
  padding-top: var(--space-3);
  border-top: 1px solid var(--line);
}
</style>
