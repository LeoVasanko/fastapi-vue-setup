<script setup lang="ts">
// Created in Vue §8.
import { computed } from 'vue'
import type { Poll } from '../stores/master'

const { poll } = defineProps<{ poll: Poll }>()

const counts = computed(() => {
  const counts = poll.options.map(() => 0)
  for (const index of Object.values(poll.votes)) counts[index]++
  return counts
})

// Scale bars relative to the leader; one avoids division by zero.
const max = computed(() => Math.max(1, ...counts.value))
</script>

<template>
  <div v-for="(option, index) in poll.options" :key="index" class="result">
    <div
      class="bar"
      :class="{ winner: counts[index] === max }"
      :style="{ width: `${100 * counts[index] / max}%` }"
    ></div>
    <span>{{ option }} · {{ counts[index] }}</span>
  </div>
</template>

<style scoped>
.result {
  display: grid;
  font-weight: bold;
}
.result > * {
  grid-area: 1 / 1;
}
.bar {
  background: linear-gradient(#fff2, #0002), #8885;
  border-radius: .4em;
}
.winner {
  background-color: #4b68;
}
span {
  padding: .5em 1em;
}
</style>
