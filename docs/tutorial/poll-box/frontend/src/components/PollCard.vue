<script setup lang="ts">
// Created in Vue §7.
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { useMasterStore } from '../stores/master'
import BarGraph from './BarGraph.vue'

const props = defineProps<{ id: string }>()
const master = useMasterStore()
const poll = computed(() => master.polls[props.id])
</script>

<template>
  <article v-if="poll">
    <h3>
      <RouterLink :to="{ name: 'poll', params: { id } }">{{ poll.question }}</RouterLink>
    </h3>
    <div v-if="!master.votedPollIds.includes(id)" class="stack">
      <button
        v-for="(option, index) in poll.options"
        :key="index"
        @click="master.submitVote(id, index)"
      >
        {{ option }}
      </button>
    </div>
    <BarGraph v-else :poll="poll" />
  </article>
</template>
