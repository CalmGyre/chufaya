<template>
  <view v-if="visible" class="cfy-modal-mask" @tap="$emit('close')">
    <view class="cfy-modal-sheet cfy-modal-sheet--sticky" @tap.stop>
      <view class="cfy-modal-header">
        <view class="pack-title-col">
          <text class="cfy-modal-title">🎒 出发鸭行前打包清单</text>
          <text class="pack-sub">本地离线持久化保存 · 飞行途中也能随时核对</text>
        </view>
        <text class="cfy-modal-close" @tap="$emit('close')">✕</text>
      </view>

      <view class="cfy-modal-body">
        <!-- 场景模板一键导入 -->
        <view class="pack-section">
          <text class="pack-label">按出行场景快速追加物品</text>
          <scroll-view scroll-x class="cfy-chip-scroll">
            <view class="cfy-chip-row">
              <view
                v-for="tpl in PACKING_TEMPLATES"
                :key="tpl.key"
                class="cfy-chip"
                @tap="applyTemplate(tpl.key)"
              >
                <text>{{ tpl.label }}</text>
              </view>
            </view>
          </scroll-view>
        </view>

        <!-- 完成度进度条 -->
        <view class="pack-progress-box">
          <view class="pack-progress-head">
            <text class="pack-progress-text">已备齐 {{ checkedCount }} / {{ items.length }}</text>
            <text class="pack-progress-pct">{{ progressPercent }}%</text>
          </view>
          <view class="pack-progress-track">
            <view class="pack-progress-fill" :style="{ width: `${progressPercent}%` }"></view>
          </view>
        </view>

        <!-- 自定义新增物品 -->
        <view class="pack-add-row">
          <input
            v-model="newItemTitle"
            class="cfy-input pack-add-input"
            maxlength="40"
            placeholder="添加物品（如：相机电池、防晒霜）..."
            confirm-type="done"
            @confirm="addCustomItem"
          />
          <button class="cfy-btn-secondary pack-add-btn" @tap="addCustomItem">添加</button>
        </view>

        <!-- 物品勾选列表 -->
        <view v-if="items.length > 0" class="pack-list">
          <view
            v-for="item in items"
            :key="item.id"
            class="pack-item"
            :class="{ checked: item.checked }"
          >
            <view class="pack-item__main" @tap="toggleItem(item.id)">
              <view class="pack-checkbox" :class="{ checked: item.checked }">
                <text v-if="item.checked" class="pack-tick">✓</text>
              </view>
              <view class="pack-item__info">
                <text class="pack-item__title">{{ item.title }}</text>
                <text class="pack-item__tag">{{ item.category }}</text>
              </view>
            </view>
            <text class="pack-item__del" @tap="removeItem(item.id)">移除</text>
          </view>
        </view>
        <view v-else class="pack-empty">
          <text class="pack-empty__text">清单暂空，点击上方场景模板一键生成吧 🐥</text>
        </view>
      </view>

      <view class="cfy-modal-footer">
        <button class="cfy-btn-ghost cfy-modal-footer__cancel" @tap="resetChecks">重置勾选</button>
        <button class="cfy-btn-primary cfy-modal-footer__confirm" @tap="$emit('close')">
          完成核对
        </button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'

interface PackingItem {
  id: string
  title: string
  category: string
  checked: boolean
}

const STORAGE_KEY = 'chufaya_packing_checklist_v1'

const PACKING_TEMPLATES: Array<{
  key: string
  label: string
  items: Array<{ title: string; category: string }>
}> = [
  {
    key: 'basic',
    label: '🧳 通用必带',
    items: [
      { title: '身份证 / 护照 / 学生证', category: '证件' },
      { title: '手机充电线 & 大容量充电宝', category: '数码' },
      { title: '便携洗漱包 & 折叠牙刷', category: '日用' },
      { title: '常用药（肠胃药 / 创可贴 / 晕车贴）', category: '健康' },
      { title: '少量现金 & 耳机', category: '随身' },
    ],
  },
  {
    key: 'beach',
    label: '🌊 海边/雨季',
    items: [
      { title: '高倍防晒霜 & 晒后修复芦荟胶', category: '护肤' },
      { title: '墨镜 & 遮阳帽', category: '防晒' },
      { title: '折叠晴雨伞 / 一次性雨衣', category: '雨具' },
      { title: '涉水拖鞋 & 手机防水袋', category: '海边' },
    ],
  },
  {
    key: 'plateau',
    label: '🏔 高原/徒步',
    items: [
      { title: '防风冲锋衣 / 轻薄羽绒内胆', category: '穿搭' },
      { title: '润唇膏 & 高保湿面霜', category: '防护' },
      { title: '葡萄糖口服液 / 保温杯', category: '高原' },
      { title: '防滑徒步鞋 & 护膝', category: '徒步' },
    ],
  },
  {
    key: 'photo',
    label: '📷 摄影出片',
    items: [
      { title: '相机 / 备用电池 / 高速 SD 卡', category: '摄影' },
      { title: '便携三脚架 / 手机稳定器', category: '器材' },
      { title: '镜头擦拭纸 & 补光小灯', category: '配件' },
      { title: '备选亮色系穿搭衣物', category: '穿搭' },
    ],
  },
  {
    key: 'winter',
    label: '❄️ 冬季/赏雪',
    items: [
      { title: '保暖羽绒服 & 抓绒内搭', category: '保暖' },
      { title: '触屏手套 / 针织帽 / 围巾', category: '配件' },
      { title: '防滑雪地靴 & 羊毛袜', category: '鞋袜' },
      { title: '暖宝宝 & 相机防寒保暖套', category: '防寒' },
    ],
  },
  {
    key: 'roadtrip',
    label: '🚗 自驾/露营',
    items: [
      { title: '驾驶证 / 行驶证 / 车载手机支架', category: '自驾' },
      { title: '车载快充 & 偏光太阳镜', category: '车用' },
      { title: '便携折叠椅 & 户外保温箱', category: '露营' },
      { title: '强光头灯 / 营地灯 & 驱蚊液', category: '户外' },
    ],
  },
]

const props = defineProps<{
  visible: boolean
}>()

defineEmits<{
  (e: 'close'): void
}>()

const items = ref<PackingItem[]>([])
const newItemTitle = ref('')

function makeDefaultItems(): PackingItem[] {
  return PACKING_TEMPLATES[0].items.map((entry, idx) => ({
    id: `pack_init_${idx}`,
    title: entry.title,
    category: entry.category,
    checked: false,
  }))
}

function persistItems(): void {
  try {
    uni.setStorageSync(STORAGE_KEY, JSON.stringify(items.value))
  } catch {
    // 忽略存储异常
  }
}

function loadItems(): void {
  try {
    const raw = uni.getStorageSync(STORAGE_KEY)
    if (typeof raw === 'string' && raw.trim()) {
      const parsed = JSON.parse(raw) as PackingItem[]
      if (Array.isArray(parsed)) {
        items.value = parsed
        return
      }
    }
  } catch {
    // 损坏数据回退默认
  }
  items.value = makeDefaultItems()
  persistItems()
}

watch(
  () => props.visible,
  (open) => {
    if (open) {
      loadItems()
    }
  },
  { immediate: true },
)

const checkedCount = computed(() => items.value.filter((it) => it.checked).length)
const progressPercent = computed(() =>
  items.value.length > 0 ? Math.round((checkedCount.value / items.value.length) * 100) : 0,
)

function applyTemplate(templateKey: string): void {
  const tpl = PACKING_TEMPLATES.find((t) => t.key === templateKey)
  if (!tpl) return
  const existingTitles = new Set(items.value.map((i) => i.title.trim()))
  let added = 0
  tpl.items.forEach((entry, idx) => {
    if (!existingTitles.has(entry.title.trim())) {
      items.value.push({
        id: `pack_${Date.now()}_${idx}`,
        title: entry.title,
        category: entry.category,
        checked: false,
      })
      existingTitles.add(entry.title.trim())
      added += 1
    }
  })
  persistItems()
  uni.showToast({
    title: added > 0 ? `已追加 ${added} 项到清单` : '该模板物品已在清单中',
    icon: 'none',
  })
}

function addCustomItem(): void {
  const title = newItemTitle.value.trim()
  if (!title) return
  items.value.unshift({
    id: `pack_custom_${Date.now()}`,
    title,
    category: '自定义',
    checked: false,
  })
  newItemTitle.value = ''
  persistItems()
}

function toggleItem(id: string): void {
  const target = items.value.find((it) => it.id === id)
  if (!target) return
  target.checked = !target.checked
  persistItems()
}

function removeItem(id: string): void {
  items.value = items.value.filter((it) => it.id !== id)
  persistItems()
}

function resetChecks(): void {
  items.value.forEach((it) => {
    it.checked = false
  })
  persistItems()
  uni.showToast({ title: '已重置全部勾选状态', icon: 'none' })
}
</script>

<style scoped lang="scss">
.pack-title-col {
  display: flex;
  flex-direction: column;
  gap: 4rpx;
}

.pack-sub {
  font-size: 21rpx;
  color: $cfy-text-muted;
}

.pack-section {
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.pack-label {
  font-size: 23rpx;
  font-weight: 600;
  color: $cfy-text-secondary;
}

.pack-progress-box {
  padding: 16rpx 18rpx;
  border-radius: 18rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border;
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.pack-progress-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.pack-progress-text {
  font-size: 24rpx;
  font-weight: 700;
  color: $cfy-text-primary;
}

.pack-progress-pct {
  font-size: 24rpx;
  font-weight: 800;
  color: $cfy-primary;
}

.pack-progress-track {
  height: 12rpx;
  border-radius: 999rpx;
  background: rgba(148, 163, 184, 0.22);
  overflow: hidden;
}

.pack-progress-fill {
  height: 100%;
  border-radius: 999rpx;
  background: linear-gradient(90deg, #06B6D4 0%, #2563EB 100%);
  transition: width 0.2s ease;
}

.pack-add-row {
  display: flex;
  gap: 12rpx;
  align-items: center;
}

.pack-add-input {
  flex: 1;
  height: 78rpx;
  min-height: 78rpx;
}

.pack-add-btn {
  height: 78rpx;
  min-height: 78rpx;
  padding: 0 26rpx;
  margin: 0;
}

.pack-list {
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}

.pack-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12rpx;
  padding: 16rpx 18rpx;
  border-radius: 18rpx;
  background: $cfy-bg-muted;
  border: 1rpx solid $cfy-border-subtle;

  &.checked {
    border-color: rgba(52, 211, 153, 0.42);
  }
}

.pack-item__main {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 14rpx;
}

.pack-checkbox {
  width: 36rpx;
  height: 36rpx;
  border-radius: 10rpx;
  border: 2rpx solid $cfy-primary;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;

  &.checked {
    background: linear-gradient(135deg, #10B981 0%, #06B6D4 100%);
    border-color: #10B981;
  }
}

.pack-tick {
  color: #FFFFFF;
  font-size: 22rpx;
  font-weight: 800;
}

.pack-item__info {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2rpx;
}

.pack-item__title {
  font-size: 25rpx;
  font-weight: 600;
  color: $cfy-text-primary;
}

.pack-item.checked .pack-item__title {
  text-decoration: line-through;
  color: $cfy-text-muted;
}

.pack-item__tag {
  font-size: 20rpx;
  color: $cfy-text-muted;
}

.pack-item__del {
  font-size: 22rpx;
  color: $cfy-danger;
  font-weight: 600;
  padding: 6rpx 10rpx;
  flex-shrink: 0;
}

.pack-empty {
  padding: 36rpx 20rpx;
  text-align: center;
}

.pack-empty__text {
  font-size: 24rpx;
  color: $cfy-text-muted;
}
</style>
