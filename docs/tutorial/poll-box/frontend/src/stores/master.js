import { defineStore } from 'pinia'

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
    submitVote(id, index) {
      if (this.votedPollIds.includes(id)) return
      if (socket?.readyState !== WebSocket.OPEN) return

      socket.send(JSON.stringify({
        type: 'vote',
        poll_id: id,
        option: index,
      }))

      this.votedPollIds.push(id)
    },
  },
})
