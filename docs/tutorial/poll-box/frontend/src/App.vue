<script setup lang="ts">
// Vue §1 heavily modified App.vue template
import { onMounted, onUnmounted } from 'vue'
import { RouterLink, RouterView } from 'vue-router'
import { useMasterStore } from './stores/master'

const master = useMasterStore()

// FastAPI §5: tie the connection lifetime to the application.
onMounted(() => master.connect())
onUnmounted(() => master.disconnect())
</script>

<template>
  <h1>Poll Box</h1>
  <nav>
    <RouterLink to="/">Home</RouterLink>
    <RouterLink to="/new">New poll</RouterLink>
  </nav>
  <main>
    <RouterView :key="$route.path" />
  </main>
</template>
