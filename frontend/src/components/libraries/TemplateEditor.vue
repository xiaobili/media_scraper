<script setup lang="ts">
import { computed, ref, watch, type ComponentPublicInstance } from "vue";
import { useI18n } from "vue-i18n";
import { updateLibrary, type LibraryUpdate } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import AppButton from "@/components/base/AppButton.vue";
import SegmentedControl from "@/components/base/SegmentedControl.vue";
import type { Library, MediaType } from "@/domain/library";
import { translateError } from "@/i18n/errors";
import {
  DEFAULT_TEMPLATES,
  TEMPLATE_VARIABLES,
  chooseTemplate,
  findUnknownVariables,
  renderTemplate,
  type TemplateContext,
  type TemplateMode,
} from "@/lib/template-render";
import { useToastStore } from "@/stores/toast";

const props = defineProps<{ library: Library }>();
const emit = defineEmits<{ saved: [library: Library] }>();

const { t } = useI18n();
const translate = (key: string): string => t(key);
const toast = useToastStore();

const MODES: TemplateMode[] = ["rename_in_place", "archive"];
const MEDIA_TYPES: MediaType[] = ["tv", "anime", "movie"];

const SAMPLE: TemplateContext = {
  title: "示例剧集",
  originalTitle: "Sample Show",
  year: 2024,
  season: 1,
  episode: 3,
  episodeEnd: 5,
  episodeTitle: "示例标题",
  quality: "1080p",
  source: "WEB-DL",
  group: "GROUP",
  ext: ".mkv",
};

const mode = ref<TemplateMode>("rename_in_place");
const templates = ref<Record<string, string>>({});
const inputs = new Map<string, HTMLTextAreaElement>();
const activeKey = ref("");
const formError = ref("");
const saving = ref(false);

const modeOptions = computed(() => [
  { value: "rename_in_place", label: t("library.templates.modeRename") },
  { value: "archive", label: t("library.templates.modeArchive") },
]);

const primaryType = computed(() => props.library.media_type);
const otherTypes = computed(() => MEDIA_TYPES.filter((type) => type !== primaryType.value));

function key(modeValue: TemplateMode, type: MediaType): string {
  return `${modeValue}-${type}`;
}

function resolveDefault(libraryValue: Library, modeValue: TemplateMode, type: MediaType): string {
  return chooseTemplate(libraryValue.templates as Record<string, unknown>, modeValue, type, false);
}

function originalValue(modeValue: TemplateMode, type: MediaType): string {
  return resolveDefault(props.library, modeValue, type);
}

function initialize(libraryValue: Library): void {
  const next: Record<string, string> = {};
  for (const modeValue of MODES) {
    for (const type of MEDIA_TYPES) {
      next[key(modeValue, type)] = resolveDefault(libraryValue, modeValue, type);
    }
  }
  templates.value = next;
  activeKey.value = key(mode.value, libraryValue.media_type);
  formError.value = "";
}

initialize(props.library);

watch(
  () => props.library.id,
  () => initialize(props.library),
);

function setInput(el: Element | ComponentPublicInstance | null, keyValue: string): void {
  if (el instanceof HTMLTextAreaElement) inputs.set(keyValue, el);
}

function onInput(keyValue: string, event: Event): void {
  templates.value[keyValue] = (event.target as HTMLTextAreaElement).value;
}

function onFocus(keyValue: string): void {
  activeKey.value = keyValue;
}

function onMode(value: string): void {
  mode.value = value as TemplateMode;
  activeKey.value = key(mode.value, primaryType.value);
  formError.value = "";
}

function activeTemplate(): string {
  return templates.value[activeKey.value] ?? "";
}

function modeOf(keyValue: string): TemplateMode {
  return keyValue.slice(0, keyValue.indexOf("-")) as TemplateMode;
}

function typeOf(keyValue: string): MediaType {
  return keyValue.slice(keyValue.indexOf("-") + 1) as MediaType;
}

function templateError(keyValue: string): string {
  const value = templates.value[keyValue] ?? "";
  if (!value.trim()) return t("library.templates.invalidEmpty");
  const unknown = findUnknownVariables(value);
  if (unknown.length) {
    return t("library.templates.invalidUnknown", { names: unknown.join(", ") });
  }
  if (modeOf(keyValue) === "rename_in_place" && value.includes("/")) {
    return t("library.templates.invalidSlash");
  }
  if (!renderTemplate(value, SAMPLE).trim()) return t("library.templates.invalidEmpty");
  return "";
}

const activeError = computed(() => templateError(activeKey.value));
const renderedPreview = computed(() => renderTemplate(activeTemplate(), SAMPLE));

const isCustom = computed(
  () => activeTemplate() !== originalValue(modeOf(activeKey.value), typeOf(activeKey.value)),
);

const warnings = computed(() => {
  const list: string[] = [];
  const value = activeTemplate();
  const modeValue = modeOf(activeKey.value);
  const type = typeOf(activeKey.value);

  if (!value.trim() || !renderedPreview.value.trim()) {
    list.push(t("library.templates.warningEmpty"));
  }
  if (findUnknownVariables(value).length > 0) {
    list.push(t("library.templates.warningUnknown"));
  }
  if (modeValue === "rename_in_place" && value.includes("/")) {
    list.push(t("library.templates.warningSlash"));
  }
  if ((type === "tv" || type === "anime") && isCustom.value && !value.includes("{episode_end")) {
    list.push(t("library.templates.warningMulti"));
  }
  return [...new Set(list)];
});

function validateAll(): string {
  for (const modeValue of MODES) {
    for (const type of MEDIA_TYPES) {
      const error = templateError(key(modeValue, type));
      if (error) return error;
    }
  }
  return "";
}

function insertVariable(name: string): void {
  const input = inputs.get(activeKey.value);
  if (!input) return;
  const token = `{${name}}`;
  const start = input.selectionStart ?? input.value.length;
  const end = input.selectionEnd ?? start;
  input.value = input.value.slice(0, start) + token + input.value.slice(end);
  input.dispatchEvent(new Event("input", { bubbles: true }));
  input.focus();
  const caret = start + token.length;
  input.setSelectionRange(caret, caret);
}

async function save(): Promise<void> {
  if (saving.value) return;
  const error = validateAll();
  if (error) {
    formError.value = error;
    return;
  }

  const patch: NonNullable<LibraryUpdate["templates"]> = {};
  for (const modeValue of MODES) {
    for (const type of MEDIA_TYPES) {
      const value = templates.value[key(modeValue, type)] ?? "";
      if (value !== DEFAULT_TEMPLATES[modeValue][type]) {
        const group = patch[modeValue] ?? {};
        group[type] = value;
        patch[modeValue] = group;
      }
    }
  }

  if (Object.keys(patch).length === 0) return;

  saving.value = true;
  formError.value = "";
  try {
    const saved = await updateLibrary(props.library.id, { templates: patch });
    initialize(saved);
    emit("saved", saved);
    toast.push("success", t("library.templates.saved"));
  } catch (error) {
    const appError = normalizeError(error);
    formError.value = translateError(translate, appError.code, appError.message);
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <div class="grid max-w-[760px] gap-4" data-testid="template-editor">
    <p class="text-xs text-muted">{{ t("library.templates.mobileHint") }}</p>
    <p v-if="formError" class="text-sm text-error" role="alert">{{ formError }}</p>

    <SegmentedControl
      :model-value="mode"
      :options="modeOptions"
      name="template-mode"
      test-id-prefix="template-mode"
      :label="t('library.tabs.templates')"
      @update:model-value="onMode"
    />

    <div class="grid gap-2">
      <label class="text-sm font-medium" :for="`template-${mode}-${primaryType}`">
        {{ t(`mediaType.${primaryType}`) }}
      </label>
      <textarea
        :id="`template-${mode}-${primaryType}`"
        :ref="(el) => setInput(el, `${mode}-${primaryType}`)"
        class="textarea min-h-[72px] w-full border border-line-strong bg-base-200 p-2 font-mono text-sm text-base-content data-[invalid=true]:border-error"
        :data-testid="`template-input-${mode}-${primaryType}`"
        :data-invalid="templateError(`${mode}-${primaryType}`) ? 'true' : null"
        :aria-invalid="templateError(`${mode}-${primaryType}`) ? 'true' : undefined"
        :value="templates[`${mode}-${primaryType}`] ?? ''"
        :placeholder="t('library.templates.placeholder')"
        spellcheck="false"
        @input="onInput(`${mode}-${primaryType}`, $event)"
        @focus="onFocus(`${mode}-${primaryType}`)"
      />
      <p v-if="templateError(`${mode}-${primaryType}`)" class="text-sm text-error">
        {{ templateError(`${mode}-${primaryType}`) }}
      </p>
    </div>

    <details class="border-t border-line pt-3">
      <summary class="cursor-pointer text-sm font-medium">
        {{ t("library.templates.otherMediaTypes") }}
      </summary>
      <div v-for="type in otherTypes" :key="type" class="grid gap-2">
        <label class="text-sm font-medium" :for="`template-${mode}-${type}`">
          {{ t(`mediaType.${type}`) }}
        </label>
        <textarea
          :id="`template-${mode}-${type}`"
          :ref="(el) => setInput(el, `${mode}-${type}`)"
          class="textarea min-h-[72px] w-full border border-line-strong bg-base-200 p-2 font-mono text-sm text-base-content data-[invalid=true]:border-error"
          :data-testid="`template-input-${mode}-${type}`"
          :data-invalid="templateError(`${mode}-${type}`) ? 'true' : null"
          :aria-invalid="templateError(`${mode}-${type}`) ? 'true' : undefined"
          :value="templates[`${mode}-${type}`] ?? ''"
          :placeholder="t('library.templates.placeholder')"
          spellcheck="false"
          @input="onInput(`${mode}-${type}`, $event)"
          @focus="onFocus(`${mode}-${type}`)"
        />
      </div>
    </details>

    <div class="grid gap-2">
      <span class="text-sm font-medium">{{ t("library.templates.variables") }}</span>
      <div class="flex flex-wrap gap-1">
        <button
          v-for="name in TEMPLATE_VARIABLES"
          :key="name"
          type="button"
          class="cursor-pointer rounded-xs border border-line-strong bg-base-200 px-2 py-0.5 font-mono text-xs text-base-content hover:bg-base-300"
          :data-testid="`template-var-${name}`"
          :aria-label="t('library.templates.insert', { name })"
          @click="insertVariable(name)"
        >
          {{ name }}
        </button>
      </div>
    </div>

    <div class="grid gap-2 rounded-xs border border-line bg-base-200 p-3">
      <div class="flex items-center gap-2">
        <span class="text-sm font-medium">{{ t("library.templates.preview") }}</span>
        <span class="rounded-xs border border-line-strong px-2 text-2xs text-muted">{{
          t("library.templates.previewLabel")
        }}</span>
      </div>
      <code class="break-words font-mono text-sm" data-testid="template-preview">
        {{ renderedPreview || t("library.templates.warningEmpty") }}
      </code>
      <p v-if="activeError" class="text-sm text-error" role="alert">{{ activeError }}</p>
      <ul
        v-if="warnings.length"
        class="m-0 pl-4 text-xs text-warning"
        data-testid="template-warnings"
      >
        <li v-for="warning in warnings" :key="warning">{{ warning }}</li>
      </ul>
    </div>

    <div class="flex justify-end">
      <AppButton
        data-testid="templates-save"
        type="button"
        variant="primary"
        :loading="saving"
        @click="save"
      >
        {{ t("library.templates.save") }}
      </AppButton>
    </div>
  </div>
</template>
