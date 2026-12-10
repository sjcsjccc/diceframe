<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { NButton, NIcon, NInput, NSpin, NTag } from 'naive-ui'
import { CopyOutline, KeyOutline, RefreshOutline, TrashOutline } from '@vicons/ionicons5'
import { api, errorMessage } from '@/api/client'
import { useConfirm } from '@/composables/useConfirm'
import { useLocale } from '@/composables/useLocale'
import { useToast } from '@/composables/useToast'
import { copyToClipboard } from '@/utils/clipboard'

type PlayerTokenEntry = {
  id: string
  label: string
  created_at: string
  last_seen_at: string
}

const { locale } = useLocale()
const toast = useToast()
const { confirm } = useConfirm()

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
    toast.success(zh() ? '已生成玩家口令（仅展示这一次，请及时复制）' : 'Player token issued')
  } catch (e: unknown) {
    toast.error(errorMessage(e))
  } finally {
    issuing.value = false
  }
}

async function copyIssued() {
  if (!issuedToken.value) return
  try {
    await copyToClipboard(issuedToken.value)
    toast.success(zh() ? '已复制玩家口令' : 'Copied')
  } catch (e: unknown) {
    toast.error(errorMessage(e))
  }
}

async function revokeToken(entry: PlayerTokenEntry) {
  const name = entry.label || entry.id
  const ok = await confirm({
    content: zh() ? `确定吊销玩家口令「${name}」吗？吊销后该玩家无法再登录或继续游玩。` : `Revoke player token "${name}"?`,
    type: 'error',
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
  <section class="player-tokens-section">
    <div class="player-tokens-head">
      <div>
        <h4>{{ zh() ? '独立玩家口令（单人自建局）' : 'Player Access Tokens (Solo Play)' }}</h4>
        <p class="muted">
          {{
            zh()
              ? '为熟人单独生成玩家口令：对方在登录页输入此口令即可自己创建和游玩单人冒险，存档与角色卡按口令相互隔离，且无法查看你的存档、管理设置或 API Key。'
              : 'Issue per-player tokens for solo play. Players only see their own solo saves and cannot access admin settings or API keys.'
          }}
        </p>
      </div>
      <NButton size="small" :loading="loading" @click="loadTokens">
        <template #icon><NIcon :component="RefreshOutline" /></template>
        {{ zh() ? '刷新' : 'Refresh' }}
      </NButton>
    </div>

    <div class="player-tokens-issue">
      <NInput
        v-model:value="label"
        :maxlength="40"
        :placeholder="zh() ? '备注名（例如：小明）' : 'Player label (e.g. Alice)'"
        @keyup.enter="issueToken"
      />
      <NButton type="primary" :loading="issuing" @click="issueToken">
        <template #icon><NIcon :component="KeyOutline" /></template>
        {{ zh() ? '生成玩家口令' : 'Issue Token' }}
      </NButton>
    </div>

    <div v-if="issuedToken" class="player-token-issued-box">
      <div class="player-token-issued-meta">
        <NTag type="warning" size="small" round>{{ zh() ? '仅显示一次' : 'Shown once' }}</NTag>
        <strong v-if="issuedLabel">{{ issuedLabel }}</strong>
      </div>
      <div class="player-token-issued-row">
        <code>{{ issuedToken }}</code>
        <NButton size="small" type="primary" secondary @click="copyIssued">
          <template #icon><NIcon :component="CopyOutline" /></template>
          {{ zh() ? '复制' : 'Copy' }}
        </NButton>
      </div>
    </div>

    <NSpin :show="loading">
      <div v-if="tokens.length" class="player-tokens-list">
        <div v-for="entry in tokens" :key="entry.id" class="player-token-row">
          <div class="player-token-info">
            <strong>{{ entry.label || (zh() ? '未命名玩家' : 'Unnamed player') }}</strong>
            <small class="muted">
              {{ zh() ? '创建于' : 'Created' }}: {{ formatTime(entry.created_at) }} ·
              {{ zh() ? '最近活跃' : 'Last active' }}: {{ formatTime(entry.last_seen_at) }}
            </small>
          </div>
          <NButton size="tiny" quaternary type="error" @click="revokeToken(entry)">
            <template #icon><NIcon :component="TrashOutline" /></template>
            {{ zh() ? '吊销' : 'Revoke' }}
          </NButton>
        </div>
      </div>
      <p v-else-if="!loading" class="muted">{{ zh() ? '暂无已生成的玩家口令' : 'No player tokens yet' }}</p>
    </NSpin>
  </section>
</template>

<style scoped>
.player-tokens-section {
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px solid var(--df-border-soft);
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.player-tokens-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.player-tokens-head h4 { margin: 0 0 4px; }
.player-tokens-head p { margin: 0; font-size: 13px; }
.player-tokens-issue {
  display: flex;
  gap: 10px;
  align-items: center;
}
.player-token-issued-box {
  padding: 12px;
  border-radius: 8px;
  border: 1px solid var(--df-accent);
  background: color-mix(in srgb, var(--df-accent) 10%, transparent);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.player-token-issued-meta {
  display: flex;
  align-items: center;
  gap: 8px;
}
.player-token-issued-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.player-token-issued-row code {
  font-family: var(--df-font-mono);
  font-size: 13px;
  word-break: break-all;
  flex: 1;
}
.player-tokens-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.player-token-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border: 1px solid var(--df-border-soft);
  border-radius: 8px;
}
.player-token-info {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
}
.player-token-info small { font-size: 12px; }
</style>
