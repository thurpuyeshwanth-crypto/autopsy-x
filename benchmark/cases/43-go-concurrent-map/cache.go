package cache

var hits = map[string]int{}

func Count(page string) {
	hits[page]++
}
