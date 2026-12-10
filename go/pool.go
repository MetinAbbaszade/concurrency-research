// Bounded worker pool: 20 jobs, at most 5 running, each sleeps 100 ms.
package main

import (
	"flag"
	"fmt"
	"log"
	"os"
	"sync"
	"time"
)

const (
	numJobs  = 20
	maxConc  = 5
	sleepDur = 100 * time.Millisecond
)

func ms(d time.Duration) float64 { return float64(d) / float64(time.Millisecond) }

func main() {
	run := flag.Int("run", 1, "run number")
	out := flag.String("out", "pool_go.csv", "CSV output path")
	flag.Parse()

	var start, end [numJobs]time.Duration
	sem := make(chan struct{}, maxConc) // buffered channel as a counting semaphore
	var wg sync.WaitGroup

	t0 := time.Now()
	for i := range numJobs {
		wg.Go(func() {
			sem <- struct{}{}
			defer func() { <-sem }()
			start[i] = time.Since(t0)
			time.Sleep(sleepDur)
			end[i] = time.Since(t0)
		})
	}
	wg.Wait()
	wall := time.Since(t0)

	f, err := os.Create(*out)
	if err != nil {
		log.Fatal(err)
	}
	defer f.Close()
	fmt.Fprintln(f, "lang,scenario,run,job_id,kind,start_ms,end_ms")
	for i := range numJobs {
		fmt.Fprintf(f, "go,baseline,%d,%d,sleep,%.3f,%.3f\n", *run, i, ms(start[i]), ms(end[i]))
	}
	fmt.Printf("go,baseline,%d,%.3f\n", *run, ms(wall))
}
