<script setup lang="ts">
// Created in Vue §1.
import { useMasterStore } from '../stores/master'

const master = useMasterStore()
</script>

<template>
  <section>
    <h2>{{ master.question || 'Create a poll' }}</h2>
    <form @submit.prevent="master.createPoll()">
      <label>Question<input type="text" v-model="master.question"></label>
      <!-- Always render one empty input for the next option. -->
      <label v-for="n in master.options.length + 1" :key="n">
        Option {{ n }}
        <input
          type="text"
          :value="master.options[n - 1] ?? ''"
          @input="master.updateOption(n - 1, ($event.target as HTMLInputElement).value)"
        >
      </label>
      <button :disabled="!master.canCreate">Create poll</button>
    </form>
  </section>
</template>

<style scoped>
section {
  display: grid;
  gap: 0.75rem;
}
</style>
