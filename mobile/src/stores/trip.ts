import { ref } from 'vue'
import { defineStore } from 'pinia'

export interface TripItem {
  id: number
  title: string
  status: 'ongoing' | 'completed'
  start_date: string | null
  end_date: string | null
  cities: string[]
  cover_url: string | null
  photo_count: number
  node_count: number
  unlocated_photo_count: number
}

export const useTripStore = defineStore('trip', () => {
  const trips = ref<TripItem[]>([])
  const ongoingTrip = ref<TripItem | null>(null)
  const loading = ref(false)

  function setTrips(list: TripItem[]): void {
    trips.value = list
    ongoingTrip.value = list.find((item) => item.status === 'ongoing') ?? null
  }

  function reset(): void {
    trips.value = []
    ongoingTrip.value = null
    loading.value = false
  }

  return {
    trips,
    ongoingTrip,
    loading,
    setTrips,
    reset,
  }
})
