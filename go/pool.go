// Bounded worker pool: 20 jobs, at most 5 running, each sleeps 100 ms.
// With --cpu, job 4 busy-spins for 1 s instead of sleeping.
package main

import (
	"flag"
	"fmt"
	"log"
	"os"
	"sync"
	"sync/atomic"
	"time"
)

const (
	numJobs  = 20
	maxConc  = 5
	sleepDur = 100 * time.Millisecond
	cpuJob   = 4
	cpuDur   = time.Second
)

func ms(d time.Duration) float64 { return float64(d) / float64(time.Millisecond) }

// spin burns CPU until the deadline passes.
func spin(d time.Duration) {
	for deadline := time.Now().Add(d); time.Now().Before(deadline); {
	}
}

// spinCallFree burns CPU until a timer sets a flag. The loop body makes no
// function calls, so only asynchronous preemption (Go 1.14+) can interrupt it.
func spinCallFree(d time.Duration) {
	var done atomic.Bool
	time.AfterFunc(d, func() { done.Store(true) })
	for !done.Load() {
	}
}

func main() {
	run := flag.Int("run", 1, "run number")
	scenario := flag.String("scenario", "baseline", "scenario label for the CSV")
	cpu := flag.Bool("cpu", false, "make job 4 CPU-bound")
	callFree := flag.Bool("callfree", false, "CPU job spins with no function calls in its loop")
	out := flag.String("out", "pool_go.csv", "CSV output path")
	flag.Parse()

	cpuWork := spin
	if *callFree {
		cpuWork = spinCallFree
	}

	var start, end [numJobs]time.Duration
	sem := make(chan struct{}, maxConc) // buffered channel as a counting semaphore
	var wg sync.WaitGroup

	t0 := time.Now()
	for i := range numJobs {
		wg.Go(func() {
			sem <- struct{}{}
			defer func() { <-sem }()
			start[i] = time.Since(t0)
			if *cpu && i == cpuJob {
				cpuWork(cpuDur)
			} else {
				time.Sleep(sleepDur)
			}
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
		kind := "sleep"
		if *cpu && i == cpuJob {
			kind = "cpu"
		}
		fmt.Fprintf(f, "go,%s,%d,%d,%s,%.3f,%.3f\n", *scenario, *run, i, kind, ms(start[i]), ms(end[i]))
	}
	fmt.Printf("go,%s,%d,%.3f\n", *scenario, *run, ms(wall))
}
