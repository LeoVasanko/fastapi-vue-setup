// Vue §§1 and 9.
import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', component: HomeView },
    {
      path: '/new',
      name: 'new',
      component: () => import('../views/NewPollView.vue'),
    },
    {
      path: '/poll/:id',
      name: 'poll',
      component: () => import('../components/PollCard.vue'),
      props: true,
    },
  ],
})

export default router
