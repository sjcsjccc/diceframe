<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Copy, KeyRound, RefreshCw, Trash2 } from 'lucide-vue-next'
import DfButton from '@/components/ui/DfButton.vue'
import DfInput from '@/components/ui/DfInput.vue'
import { api, errorMessage } from '@/api/client'
import { copyToClipboard } from '@/lib/browser'
import { useAppLocale } from '@/lib/i18n'
import { useToastStore } from '@/stores/useToastStore'

type PlayerTokenEntry = {
  id: string
  label: string
  created_at: string
  last_seen_at: string
}

const { locale } = useAppLocale()
const toast = useToastStore()

const label = ref('')
const issuing = ref(false)
const loading = ref(false)
const issuedToken = ref('')
const issuedLabel = ref('')
const tokens = ref<PlayerTokenEntry[]>([])

const zh = () => locale.value === 'zh-CN'

function formatTime(iso: string) {
  if (!iso) return zh() ? '尚未使用' : 'Never'
  try {
    return new Date(iso).toLocaleString()
  } catch {
    return iso
  }
}

async function loadTokens() {
  loading.value = true
  try {
    const res = await api<{ ok: boolean; tokens: PlayerTokenEntry[] }>('/player-tokens')
    tokens.value = res.tokens || []
  } catch (e: unknown) {
    toast.error(errorMessage(e))
  } finally {
    loading.value = false
  }
}

async function issueToken() {
  issuing.value = true
  try {
    const res = await api<{ ok: boolean; token: string; entry: PlayerTokenEntry }>('/player-tokens', {
      method: 'POST',
      body: JSON.stringify({ label: label.value.trim() }),
    })
    issuedToken.value = res.token
    issuedLabel.value = res.entry?.label || ''
    label.value = ''
    await loadTokens()
    toast.success(zh() ? '已生成玩家口令（仅展示这一次，请及时复制）' : 'Player token issued (shown once)')
  } catch (e: unknown) {
    toast.error(errorMessage(e))
  } finally {
    issuing.value = false
  }
}

async function copyIssued() {
  if (!issuedToken.value) return
  try {
    const ok = await copyToClipboard(issuedToken.value)
    if (ok) toast.success(zh() ? '已复制玩家口令' : 'Copied')
    else toast.error(zh() ? '复制失败，请手动选中复制' : 'Copy failed')
  } catch (e: unknown) {
    toast.error(errorMessage(e))
  }
}

async function revokeToken(entry: PlayerTokenEntry) {
  const name = entry.label || entry.id
  const ok = await toast.confirm({
    title: zh() ? '吊销玩家口令' : 'Revoke Player Token',
    content: zh()
      ? `确定吊销玩家口令「${name}」吗？吊销后该玩家无法再登录或继续游玩。`
      : `Revoke player token "${name}"? They will lose access immediately.`,
    danger: true,
  })
  if (!ok) return
  try {
    await api(`/player-tokens/${encodeURIComponent(entry.id)}`, { method: 'DELETE' })
    toast.success(zh() ? '已吊销玩家口令' : 'Revoked')
    await loadTokens()
  } catch (e: unknown) {
    toast.error(errorMessage(e))
  }
}

onMounted(() => {
  void loadTokens()
})
</script>

<template>
  <section class="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-1)] divide-y divide-[var(--border-subtle)]">
    <header class="px-4 py-3 flex items-start justify-between gap-3">
      <div class="space-y-1">
        <h3 class="text-sm font-semibold inline-flex items-center gap-2">
          <KeyRound class="h-4 w-4 text-[var(--accent-strong)]" />
          <span>{{ zh() ? '独立玩家口令（单人自建局）' : 'Player Access Tokens (Solo Play)' }}</span>
        </h3>
        <p class="text-xs text-[var(--text-muted)]">
          {{
            zh()
              ? '为熟人单独生成玩家口令：对方在登录页输入此口令即可自己创建和游玩单人冒险，存档与角色卡按口令相互隔离，且无法查看你的存档、管理设置或 API Key。'
              : 'Issue per-player tokens for solo play. Players only see their own solo saves and cannot access admin settings or API keys.'
          }}
        </p>
      </div>
      <DfButton size="xs" :loading="loading" @click="loadTokens">
        <RefreshCw class="h-3 w-3" />
        <span>{{ zh() ? '刷新' : 'Refresh' }}</span>
      </DfButton>
    </header>

    <div class="p-4 space-y-3">
      <div class="flex flex-col sm:flex-row gap-2">
        <DfInput
          v-model="label"
          class="flex-1"
          :maxlength="40"
          :placeholder="zh() ? '备注名（例如：小明）' : 'Player label (e.g. Alice)'"
          @keydown.enter.prevent="issueToken"
        />
        <DfButton size="sm" variant="primary" :loading="issuing" @click="issueToken">
          <KeyRound class="h-3.5 w-3.5" />
          <span>{{ zh() ? '生成玩家口令' : 'Issue Token' }}</span>
        </DfButton>
      </div>

      <div
        v-if="issuedToken"
        class="rounded-xl border border-[var(--accent-border)] bg-[var(--accent-soft)]/50 p-3 space-y-2"
      >
        <div class="flex items-center gap-2 text-xs">
          <span class="px-2 py-0.5 rounded-full bg-[var(--warning-soft)] text-[var(--warning)] font-medium">
            {{ zh() ? '仅显示一次' : 'Shown once' }}
          </span>
          <strong v-if="issuedLabel" class="text-[var(--text-primary)]">{{ issuedLabel }}</strong>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <code class="flex-1 min-w-0 break-all font-mono text-xs px-2.5 py-1.5 rounded-lg bg-[var(--bg-surface-1)] border border-[var(--border-subtle)] text-[var(--text-primary)]">
            {{ issuedToken }}
          </code>
          <DfButton size="xs" variant="primary" @click="copyIssued">
            <Copy class="h-3.5 w-3.5" />
            <span>{{ zh() ? '复制' : 'Copy' }}</span>
          </DfButton>
        </div>
      </div>

      <div v-if="tokens.length" class="space-y-2">
        <div
          v-for="entry in tokens"
          :key="entry.id"
          class="flex items-center justify-between gap-3 px-3 py-2.5 rounded-lg bg-[var(--bg-surface-2)]"
        >
          <div class="min-w-0">
            <div class="text-xs font-semibold text-[var(--text-primary)] truncate">
              {{ entry.label || (zh() ? '未命名玩家' : 'Unnamed player') }}
            </div>
            <div class="text-[11px] text-[var(--text-muted)] truncate">
              {{ zh() ? '创建于' : 'Created' }}: {{ formatTime(entry.created_at) }} ·
              {{ zh() ? '最近活跃' : 'Last active' }}: {{ formatTime(entry.last_seen_at) }}
            </div>
          </div>
          <DfButton size="xs" variant="danger" @click="revokeToken(entry)">
            <Trash2 class="h-3.5 w-3.5" />
            <span>{{ zh() ? '吊销' : 'Revoke' }}</span>
          </DfButton>
        </div>
      </div>
      <p v-else-if="!loading" class="text-xs text-[var(--text-muted)]">
        {{ zh() ? '暂无已生成的玩家口令' : 'No player tokens yet' }}
      </p>
    </div>
  </section>
</template>
