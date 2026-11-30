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
    <form class="grid gap-4" @submit.prevent="onSubmit">
      <p v-if="formError" class="text-sm text-error" role="alert">{{ formError }}</p>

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

      <div v-if="result" class="grid gap-2 rounded-xs border border-line bg-base-200 p-4">
        <StatusBadge
          :tone="writable ? 'success' : 'warning'"
          :label="writable ? t('common.writable') : t('common.readOnly')"
        />
        <p class="text-sm">{{ result.message }}</p>
        <CapabilityChips :capabilities="result.capabilities" />
        <p class="font-mono text-2xs text-faint">
          {{ t("source.driver") }}: {{ result.capabilities.driver }}
          <template v-if="checkedAt !== null">
            · {{ t("source.lastChecked") }}: {{ formatDateTime(checkedAt) }}
          </template>
        </p>
      </div>

      <div class="flex justify-end gap-3 border-t border-line pt-3">
        <AppButton type="button" @click="close">{{ t("common.cancel") }}</AppButton>
        <AppButton type="submit" variant="primary" :loading="submitting">
          {{ t("source.preflightRun") }}
        </AppButton>
      </div>
    </form>
  </Drawer>
</template>

