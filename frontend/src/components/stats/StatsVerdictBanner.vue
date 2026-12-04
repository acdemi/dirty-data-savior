<template>
  <section
    class="flex flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3"
    :class="tone.container"
    :data-status="status"
    role="status"
  >
    <div class="flex min-w-0 items-start gap-3">
      <span class="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full text-sm font-black" :class="tone.icon">
        {{ tone.symbol }}
      </span>
      <div class="min-w-0">
        <div class="flex flex-wrap items-center gap-2">
          <p class="text-sm font-bold text-slate-900">{{ title }}</p>
          <span v-if="badge" class="rounded-full bg-white/75 px-2 py-0.5 text-[10px] font-bold text-slate-600 ring-1 ring-slate-200">
            {{ badge }}
          </span>
        </div>
        <p v-if="detail" class="mt-1 text-xs leading-relaxed text-slate-600 tabular-nums">{{ detail }}</p>
      </div>
    </div>
    <span class="shrink-0 rounded-full bg-white/65 px-2.5 py-1 text-[10px] font-bold tracking-wide" :class="tone.label">
      {{ tone.text }}
    </span>
  </section>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  status: {
    type: String,
    default: 'info',
    validator: (value) => ['significant', 'nonsignificant', 'warning', 'info'].includes(value),
  },
  title: { type: String, required: true },
  detail: { type: String, default: '' },
  badge: { type: String, default: '' },
})

const TONES = {
  significant: {
    container: 'border-emerald-200 bg-emerald-50/80',
    icon: 'bg-emerald-600 text-white',
    symbol: '✓',
    label: 'text-emerald-700',
    text: '显著',
  },
  nonsignificant: {
    container: 'border-slate-200 bg-slate-50',
    icon: 'bg-slate-500 text-white',
    symbol: '–',
    label: 'text-slate-600',
    text: '不显著',
  },
  warning: {
    container: 'border-amber-200 bg-amber-50/80',
    icon: 'bg-amber-500 text-white',
    symbol: '!',
    label: 'text-amber-700',
    text: '需留意',
  },
  info: {
    container: 'border-indigo-200 bg-indigo-50/70',
    icon: 'bg-indigo-600 text-white',
    symbol: 'i',
    label: 'text-indigo-700',
    text: '结论',
  },
}

const tone = computed(() => TONES[props.status])
</script>
