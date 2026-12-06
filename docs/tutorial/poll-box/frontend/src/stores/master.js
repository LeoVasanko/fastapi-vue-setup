// Vue §§2–8 unless noted otherwise.
import { defineStore } from 'pinia'

// FastAPI §5: all store instances share this connection.
let socket

export const useMasterStore = defineStore('master', {
  state: () => ({
    question: '',
    options: [],
    polls: {},
    votedPollIds: [],
  }),
  getters: {
    canCreate: state => Boolean(state.question.trim()) && state.options.length >= 2,
    sortedPolls: state =>
      Object.entries(state.polls).sort(([, a], [, b]) =>
        a.question.localeCompare(b.question),
      ),
  },
  actions: {
    // FastAPI §5: replace local state whenever the server broadcasts.
    connect() {
      socket = new WebSocket('/api/ws')

      socket.onmessage = event => {
        this.polls = JSON.parse(event.data)
      }
    },
    disconnect() {
      socket?.close()
      socket = undefined
    },
    updateOption(index, value) {
      this.options[index] = value

      while (this.options.at(-1) === '') {
        this.options.pop()
      }
    },
    // FastAPI §2: the server owns new polls instead of the local store.
    async createPoll() {
      if (!this.canCreate) return

      const id = crypto.randomUUID()
      const poll = {
        question: this.question.trim(),
        options: this.options.map(option => option.trim()).filter(Boolean),
        votes: {},
      }

      const response = await fetch(`/api/polls/${id}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(poll),
      })

      if (!response.ok) throw new Error('Could not create poll')

      this.question = ''
      this.options = []
    },
    // Kanta §6: send an atomic command while retaining immediate local feedback.
    submitVote(id, index) {
      if (this.votedPollIds.includes(id)) return
      if (socket?.readyState !== WebSocket.OPEN) return
      // The next server broadcast replaces this optimistic local vote.
      this.polls[id].votes.local = index
      this.votedPollIds.push(id)
      socket.send(JSON.stringify({
        type: 'vote',
        poll_id: id,
        option: index,
      }))
    },
  },
})
