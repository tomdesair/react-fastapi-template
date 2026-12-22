import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import "./App.css";
import fastapiLogo from "@/assets/fastapi.svg";
import reactLogo from "@/assets/react.svg";
import { CounterCard } from "@/components/counters/counter-card/CounterCard";
import { HoneycombColorPicker } from "@/components/counters/honeycomb-color-picker/HoneycombColorPicker";
import { Button } from "@/components/ui/button";
import {
  COUNTERS_COLLECTION_HREF,
  countersQueryKey,
  countersQueryPrefix,
  createCounter,
  deleteCounter,
  getCounters,
  incrementCounter,
} from "@/services/counters";
import type { Link } from "@/services/hateoas";

function App() {
  const queryClient = useQueryClient();
  const [newColor, setNewColor] = useState("#22c55e");
  const [pageHref, setPageHref] = useState(COUNTERS_COLLECTION_HREF);
  const countersQuery = useQuery({
    queryKey: countersQueryKey(pageHref),
    queryFn: () => getCounters(pageHref),
  });
  const createMutation = useMutation({
    mutationFn: ({ link, color }: { link: Link; color: string }) =>
      createCounter(link, color),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: countersQueryPrefix }),
  });
  const incrementMutation = useMutation({
    mutationFn: (link: Link) => incrementCounter(link),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: countersQueryPrefix }),
  });
  const deleteMutation = useMutation({
    mutationFn: (link: Link) => deleteCounter(link),
    onSuccess: () => {
      const page = countersQuery.data;
      // Removing the only visible row on a later page would make the current
      // page out of range (422), so follow the server's previous relation.
      if (page && page.items.length === 1 && page.links.previous) {
        setPageHref(page.links.previous.href);
      }
      return queryClient.invalidateQueries({ queryKey: countersQueryPrefix });
    },
  });

  const createLink = countersQuery.data?.links.create;
  const previousLink = countersQuery.data?.links.previous;
  const nextLink = countersQuery.data?.links.next;

  function addCounter(color: string) {
    if (!createLink) {
      return;
    }
    // A color click is the creation action; retaining it as the controlled
    // value gives the picker visible feedback after a successful or failed add.
    setNewColor(color);
    createMutation.mutate({ link: createLink, color });
  }

  return (
    // All server state remains in TanStack Query. Invalidating after each
    // mutation refetches the backend as the authority instead of maintaining a
    // second client-side list that can drift from persisted records.
    <div className="min-h-screen bg-background p-8">
      <main className="container mx-auto max-w-5xl">
        <div className="mb-12 flex items-center justify-center gap-8">
          <a
            href="https://fastapi.tiangolo.com"
            target="_blank"
            className="transition-transform hover:scale-110"
          >
            <img
              src={fastapiLogo}
              className="h-16 w-16 animate-spin-slow"
              alt="FastAPI logo"
            />
          </a>
          <span className="text-4xl font-bold text-muted-foreground">+</span>
          <a
            href="https://react.dev"
            target="_blank"
            className="transition-transform hover:scale-110"
          >
            <img
              src={reactLogo}
              className="h-16 w-16 animate-spin-slow"
              alt="React logo"
            />
          </a>
        </div>

        <div className="space-y-4 text-center">
          <h1 className="bg-gradient-to-r from-primary/70 to-primary bg-clip-text text-4xl font-bold text-transparent">
            React + FastAPI Counters
          </h1>
          <p className="mx-auto max-w-2xl text-lg text-muted-foreground">
            Create color-coded counters and keep every value in a persistent
            SQLite database.
          </p>
        </div>

        {createLink && (
          <section className="mx-auto mt-10 max-w-xl rounded-lg bg-card p-6 shadow-lg">
            <div className="min-w-0 w-full">
              <HoneycombColorPicker
                value={newColor}
                disabled={createMutation.isPending}
                onSelect={addCounter}
              />
            </div>
            {createMutation.isError && (
              <p role="alert" className="mt-3 text-sm text-destructive">
                {createMutation.error.message}
              </p>
            )}
          </section>
        )}

        <section className="mt-8" aria-label="Counters">
          {countersQuery.isPending ? (
            <p className="text-center text-muted-foreground">
              Loading counters...
            </p>
          ) : countersQuery.isError ? (
            <p role="alert" className="text-center text-destructive">
              Counters are unavailable.
            </p>
          ) : (
            <>
              <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
                {countersQuery.data.items.map((counter) => (
                  <CounterCard
                    key={counter.id}
                    counter={counter}
                    disabled={
                      // A single pending mutation blocks duplicate actions across
                      // cards, preventing stale request ordering from overwriting
                      // the list after a delete or increment.
                      incrementMutation.isPending || deleteMutation.isPending
                    }
                    onIncrement={(link) => incrementMutation.mutate(link)}
                    onDelete={(link) => deleteMutation.mutate(link)}
                  />
                ))}
              </div>
              {(previousLink || nextLink) && (
                <nav
                  aria-label="Counter pagination"
                  className="mt-8 flex items-center justify-center gap-4"
                >
                  {previousLink && (
                    <Button
                      variant="outline"
                      onClick={() => setPageHref(previousLink.href)}
                    >
                      Previous
                    </Button>
                  )}
                  <span className="text-sm text-muted-foreground">
                    Page {countersQuery.data.page} of{" "}
                    {countersQuery.data.totalPages}
                  </span>
                  {nextLink && (
                    <Button
                      variant="outline"
                      onClick={() => setPageHref(nextLink.href)}
                    >
                      Next
                    </Button>
                  )}
                </nav>
              )}
            </>
          )}
          {incrementMutation.isError && (
            <p role="alert" className="mt-4 text-center text-destructive">
              {incrementMutation.error.message}
            </p>
          )}
          {deleteMutation.isError && (
            <p role="alert" className="mt-4 text-center text-destructive">
              {deleteMutation.error.message}
            </p>
          )}
        </section>
      </main>

      <footer className="mt-16 text-center text-sm text-muted-foreground">
        Backend data is stored in <code>database.db</code>.
      </footer>
    </div>
  );
}

export default App;
