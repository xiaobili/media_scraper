<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { useQuery, useQueryClient } from "@tanstack/vue-query";
import { useRouter } from "vue-router";
import { createLibrary, listLibraries } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import { listSources } from "@/api/sources";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";
import Banner from "@/components/base/Banner.vue";
import EmptyState from "@/components/base/EmptyState.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import Field from "@/components/base/Field.vue";
import PathInput from "@/components/base/PathInput.vue";
import PathText from "@/components/base/PathText.vue";
import SegmentedControl from "@/components/base/SegmentedControl.vue";
import {
  choiceFromFallback,
  defaultFallbackFor,
  defaultProviderFor,
  fallbackFromChoice,
  findRootConflicts,
  libraryFormSchema,
  toLibraryCreate,
  type FallbackChoice,
  type Library,
  type MediaType,
  type Provider,
} from "@/domain/library";
import type { Source } from "@/domain/source";
import { translateError } from "@/i18n/errors";
import { providerLabelKey } from "@/lib/labels";
import { pathOverlaps } from "@/lib/paths";
import { useToastStore } from "@/stores/toast";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const router = useRouter();
const queryClient = useQueryClient();
const toast = useToastStore();

const sourcesQuery = useQuery({ queryKey: queryKeys.sources, queryFn: listSources });
const librariesQuery = useQuery({ queryKey: queryKeys.libraries, queryFn: listLibraries });

const sources = computed<Source[]>(() => sourcesQuery.data.value ?? []);
const libraries = computed<Library[]>(() => librariesQuery.data.value ?? []);
const sourcesError = computed(() =>
  sourcesQuery.error.value ? normalizeError(sourcesQuery.error.value) : null,
);
const sourcesBlocked = computed(() => !sourcesQuery.isPending.value && sources.value.length === 0);

interface WizardForm {
  name: string;
  media_type: MediaType;
  endpoint_id: number | null;
  root_path: string;
  default_provider: Provider;
  provider_fallback: Provider[];
  language: string;
  auto_execute: boolean;
}

const form = reactive<WizardForm>({
  name: "",
  media_type: "tv",
  endpoint_id: null,
  root_path: "",
  default_provider: defaultProviderFor("tv"),
  provider_fallback: defaultFallbackFor("tv"),
  language: "zh-CN",
  auto_execute: false,
});

const step = ref(1);
const nameError = ref("");
const endpointError = ref("");
const rootError = ref("");
const createError = ref("");
const submitting = ref(false);
const providerTouched = ref(false);
const fallbackTouched = ref(false);
const serverConflicts = ref<Library[]>([]);

const stepLabels = computed(() => [
  t("library.stepBasic"),
  t("library.stepSource"),
  t("library.stepMetadata"),
]);
const mediaTypeOptions = computed(() => [
  { value: "tv", label: t("mediaType.tv") },
  { value: "anime", label: t("mediaType.anime") },
  { value: "movie", label: t("mediaType.movie") },
]);
const providerOptions = computed(() => [
  { value: "tmdb", label: t("provider.tmdb") },
  { value: "bangumi", label: t("provider.bangumi") },
]);
const fallbackOptions = computed(() => [
  { value: "none", label: t("library.fallbackNone") },
  { value: "tmdb", label: t("provider.tmdb") },
  { value: "bangumi", label: t("provider.bangumi") },
  { value: "bangumi_tmdb", label: t("library.fallbackBangumiTmdb") },
]);

const providerLabel = computed(() => t(providerLabelKey(form.default_provider)));
const fallbackLabel = computed(() => {
  if (form.provider_fallback.length === 0) return t("library.fallbackNone");
  if (form.provider_fallback.includes("bangumi") && form.provider_fallback.includes("tmdb")) {
    return t("library.fallbackBangumiTmdb");
  }
  return t(providerLabelKey(form.provider_fallback[0] ?? "tmdb"));
});
const fallbackChoice = computed(() => choiceFromFallback(form.provider_fallback));
const selectedSource = computed(
  () => sources.value.find((item) => item.id === form.endpoint_id) ?? null,
);
const sourceBrowseRoot = computed(() => {
  const source = selectedSource.value;
  if (!source) return "/";
  return source.type === "local" ? (source.base_path ?? "/") : "/";
});

function safeOverlap(first: string, second: string): boolean {
  try {
    return pathOverlaps(first, second);
  } catch {
    return false;
  }
}

const conflicts = computed<Library[]>(() => {
  if (!form.endpoint_id) return [];
  const root = form.root_path;
  if (!root.startsWith("/") || root.includes("..") || root.includes("\\") || root.includes("\0")) {
    return [];
  }
  try {
    return findRootConflicts(root, form.endpoint_id, libraries.value);
  } catch {
    return [];
  }
});

const conflictList = computed<Library[]>(() => {
  const map = new Map<number, Library>();
  for (const library of [...conflicts.value, ...serverConflicts.value]) {
    map.set(library.id, library);
  }
  return [...map.values()];
});

watch(
  () => [form.root_path, form.endpoint_id] as const,
  () => {
    serverConflicts.value = [];
    createError.value = "";
  },
);

function goToSources(): void {
  void router.push({ name: "sources" });
}

function goToLibraries(): void {
  void router.push({ name: "libraries" });
}

function onMediaTypeChange(value: string): void {
  form.media_type = value as MediaType;
  if (!providerTouched.value) form.default_provider = defaultProviderFor(form.media_type);
  if (!fallbackTouched.value) form.provider_fallback = defaultFallbackFor(form.media_type);
}

function onSourceChange(event: Event): void {
  const value = (event.target as HTMLSelectElement).value;
  form.endpoint_id = value ? Number(value) : null;
  endpointError.value = "";
  const source = sources.value.find((item) => item.id === form.endpoint_id);
  if (source) form.root_path = source.type === "local" ? (source.base_path ?? "") : "/";
  rootError.value = "";
}

function onProviderChange(event: Event): void {
  form.default_provider = (event.target as HTMLSelectElement).value as Provider;
  providerTouched.value = true;
}

function onFallbackChange(event: Event): void {
  form.provider_fallback = fallbackFromChoice(
    (event.target as HTMLSelectElement).value as FallbackChoice,
  );
  fallbackTouched.value = true;
}

function validateStep1(): boolean {
  nameError.value = form.name.trim() ? "" : t("validation.nameRequired");
  return !nameError.value;
}

function validateStep2(): boolean {
  endpointError.value = form.endpoint_id ? "" : t("validation.endpointRequired");
  if (!form.root_path) {
    rootError.value = t("validation.pathRequired");
  } else if (!form.root_path.startsWith("/")) {
    rootError.value = t("validation.pathAbsolute");
  } else if (
    form.root_path.includes("..") ||
    form.root_path.includes("\\") ||
    form.root_path.includes("\0")
  ) {
    rootError.value = t("validation.pathIllegal");
  } else {
    rootError.value = "";
  }
  return !endpointError.value && !rootError.value;
}

function next(): void {
  if (step.value === 1) {
    if (validateStep1()) step.value = 2;
    return;
  }
  if (step.value === 2) {
    if (validateStep2()) step.value = 3;
  }
}

function previous(): void {
  if (step.value > 1) step.value -= 1;
}

async function create(): Promise<void> {
  if (submitting.value || conflictList.value.length > 0) return;
  createError.value = "";
  if (!validateStep1()) {
    step.value = 1;
    return;
  }
  if (!validateStep2()) {
    step.value = 2;
    return;
  }

  const parsed = libraryFormSchema.safeParse({
    ...form,
    endpoint_id: form.endpoint_id ?? 0,
  });
  if (!parsed.success) {
    createError.value = t(parsed.error.issues[0]?.message ?? "validation.nameRequired");
    return;
  }

  submitting.value = true;
  try {
    const saved = await createLibrary(toLibraryCreate(parsed.data));
    toast.push("success", t("library.created"));
    await queryClient.invalidateQueries({ queryKey: queryKeys.libraries });
    await router.push({ name: "libraryDetail", params: { id: saved.id } });
  } catch (error) {
    const appError = normalizeError(error);
    if (appError.code === 40902) {
      createError.value = appError.message;
      serverConflicts.value = form.endpoint_id
        ? libraries.value.filter(
            (library) =>
              library.endpoint_id === form.endpoint_id &&
              safeOverlap(library.root_path, form.root_path),
          )
        : [];
    } else if (appError.code === 40001 && appError.message.includes("根路径")) {
      rootError.value = appError.message;
      step.value = 2;
    } else {
      createError.value = translateError(translate, appError.code, appError.message);
    }
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="page wizard-page grid gap-5">
    <header>
      <div>
        <h1 class="text-[32px]">{{ t("library.createTitle") }}</h1>
        <p class="max-w-[60ch] text-sm text-muted">{{ t("library.description") }}</p>
      </div>
    </header>

    <ErrorState
      v-if="sourcesError"
      :code="sourcesError.code"
      :title="t('source.title')"
      :message="sourcesError.message"
      retryable
      @retry="sourcesQuery.refetch()"
    />
    <EmptyState
      v-else-if="sourcesBlocked"
      :title="t('library.noSourcesTitle')"
      :description="t('library.noSourcesBody')"
    >
      <AppButton variant="primary" @click="goToSources">
        {{ t("library.goToSources") }}
      </AppButton>
    </EmptyState>

    <section v-else class="grid max-w-[720px] gap-5">
      <ol class="wizard__steps steps" data-testid="wizard-steps">
        <li
          v-for="(label, index) in stepLabels"
          :key="label"
          class="step"
          :class="{ 'step-primary': step >= index + 1 }"
          :data-content="index + 1"
          :aria-current="step === index + 1 ? 'step' : undefined"
        >
          {{ label }}
        </li>
      </ol>

      <form class="grid gap-4" @submit.prevent="create">
        <section v-if="step === 1" class="grid gap-4">
          <Field id="wizard-name" :label="t('library.name')" :error="nameError" required>
            <template #default="{ id, describedBy, invalid }">
              <AppInput
                :id="id"
                v-model="form.name"
                data-testid="wizard-name"
                :described-by="describedBy"
                :invalid="invalid"
                autofocus
              />
            </template>
          </Field>

          <div class="grid gap-2">
            <span class="text-sm font-medium">{{ t("library.mediaType") }}</span>
            <SegmentedControl
              data-testid="wizard-media-type"
              :model-value="form.media_type"
              :options="mediaTypeOptions"
              name="wizard-media-type"
              :label="t('library.mediaType')"
              @update:model-value="onMediaTypeChange"
            />
          </div>

          <dl
            class="m-0 flex flex-wrap gap-5 rounded-xs border border-line bg-base-200 px-4 py-3 text-sm [&_dt]:text-xs [&_dt]:text-muted [&_dd]:m-0"
          >
            <div>
              <dt>{{ t("library.defaultProvider") }}</dt>
              <dd>{{ providerLabel }}</dd>
            </div>
            <div>
              <dt>{{ t("library.fallback") }}</dt>
              <dd>{{ fallbackLabel }}</dd>
            </div>
          </dl>

          <div class="flex justify-end gap-3 border-t border-line pt-3">
            <AppButton type="button" @click="goToLibraries">{{ t("common.cancel") }}</AppButton>
            <AppButton data-testid="wizard-next" type="button" variant="primary" @click="next">
              {{ t("common.next") }}
            </AppButton>
          </div>
        </section>

        <section v-else-if="step === 2" class="grid gap-4">
          <div class="grid gap-2">
            <label class="text-sm font-medium" for="wizard-source">{{ t("library.source") }}</label>
            <select
              id="wizard-source"
              data-testid="wizard-source"
              class="select select-sm max-sm:min-h-11"
              :value="form.endpoint_id ?? ''"
              @change="onSourceChange"
            >
              <option value="">{{ t("library.selectSource") }}</option>
              <option v-for="source in sources" :key="source.id" :value="source.id">
                {{ source.name }}
              </option>
            </select>
            <p v-if="endpointError" class="text-sm text-error" role="alert">{{ endpointError }}</p>
          </div>

          <Field
            id="wizard-root-path"
            :label="t('library.rootPath')"
            :hint="t('library.rootPathHint')"
            :error="rootError"
            required
          >
            <template #default="{ id, describedBy, invalid }">
              <PathInput
                :id="id"
                v-model="form.root_path"
                data-testid="wizard-root-path"
                mode="source"
                :source-id="form.endpoint_id"
                :root-path="sourceBrowseRoot"
                :start-path="sourceBrowseRoot"
                mono
                :described-by="describedBy"
                :invalid="invalid"
              />
            </template>
          </Field>

          <div
            v-if="conflictList.length"
            class="grid gap-2 rounded-xs border border-warning bg-base-200 p-4 text-sm [&_h2]:text-base [&_ul]:m-0 [&_ul]:list-disc [&_ul]:pl-4 [&_ul]:text-muted"
            role="alert"
          >
            <h2>{{ t("library.rootConflictTitle") }}</h2>
            <p>{{ t("library.rootConflictBody") }}</p>
            <ul>
              <li v-for="conflict in conflictList" :key="conflict.id">
                {{ conflict.name }} <PathText :path="conflict.root_path" />
              </li>
            </ul>
          </div>

          <div class="flex justify-end gap-3 border-t border-line pt-3">
            <AppButton data-testid="wizard-back" type="button" @click="previous">
              {{ t("common.previous") }}
            </AppButton>
            <AppButton data-testid="wizard-next" type="button" variant="primary" @click="next">
              {{ t("common.next") }}
            </AppButton>
          </div>
        </section>

        <section v-else class="grid gap-4">
          <div class="grid gap-2">
            <label class="text-sm font-medium" for="wizard-provider">
              {{ t("library.defaultProvider") }}
            </label>
            <select
              id="wizard-provider"
              data-testid="wizard-provider"
              class="select select-sm max-sm:min-h-11"
              :value="form.default_provider"
              @change="onProviderChange"
            >
              <option v-for="option in providerOptions" :key="option.value" :value="option.value">
                {{ option.label }}
              </option>
            </select>
          </div>

          <div class="grid gap-2">
            <label class="text-sm font-medium" for="wizard-fallback">{{
              t("library.fallback")
            }}</label>
            <select
              id="wizard-fallback"
              data-testid="wizard-fallback"
              class="select select-sm max-sm:min-h-11"
              :value="fallbackChoice"
              @change="onFallbackChange"
            >
              <option v-for="option in fallbackOptions" :key="option.value" :value="option.value">
                {{ option.label }}
              </option>
            </select>
          </div>

          <Field id="wizard-language" :label="t('library.language')" required>
            <template #default="{ id, describedBy, invalid }">
              <AppInput
                :id="id"
                v-model="form.language"
                data-testid="wizard-language"
                :described-by="describedBy"
                :invalid="invalid"
              />
            </template>
          </Field>

          <label class="inline-flex items-center gap-2 text-sm">
            <input
              id="wizard-auto-execute"
              v-model="form.auto_execute"
              data-testid="wizard-auto-execute"
              type="checkbox"
            />
            <span>{{ t("library.autoExecute") }}</span>
          </label>
          <p class="text-xs text-muted">{{ t("library.autoExecuteNote") }}</p>
          <Banner tone="info">{{ t("library.useDefaultsNote") }}</Banner>

          <div
            v-if="conflictList.length"
            class="grid gap-2 rounded-xs border border-warning bg-base-200 p-4 text-sm [&_h2]:text-base [&_ul]:m-0 [&_ul]:list-disc [&_ul]:pl-4 [&_ul]:text-muted"
            role="alert"
          >
            <h2>{{ t("library.rootConflictTitle") }}</h2>
            <p>{{ t("library.rootConflictBody") }}</p>
            <ul>
              <li v-for="conflict in conflictList" :key="conflict.id">
                {{ conflict.name }} <PathText :path="conflict.root_path" />
              </li>
            </ul>
          </div>
          <p v-if="createError" class="text-sm text-error" role="alert">{{ createError }}</p>

          <div class="flex justify-end gap-3 border-t border-line pt-3">
            <AppButton data-testid="wizard-back" type="button" @click="previous">
              {{ t("common.previous") }}
            </AppButton>
            <AppButton
              data-testid="wizard-create"
              type="button"
              variant="primary"
              :loading="submitting"
              :disabled="conflictList.length > 0"
              @click="create"
            >
              {{ t("library.add") }}
            </AppButton>
          </div>
        </section>
      </form>
    </section>
  </div>
</template>
