<script setup lang="ts">
// Vue §8.
import PollCard from '../components/PollCard.vue'
import { useMasterStore } from '../stores/master'

const master = useMasterStore()
</script>

<template>
  <section>
    <h2>Polls</h2>
    <p v-if="master.sortedPolls.length === 0">No polls yet.</p>
    <div v-else class="cards">
      <PollCard
        v-for="[id, poll] in master.sortedPolls"
        :key="id"
        :id="id"
      />
    </div>
  </section>
</template>
