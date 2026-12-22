import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Counter } from "@/services/counters";
import type { Link } from "@/services/hateoas";

type CounterCardProps = {
  counter: Counter;
  disabled: boolean;
  onIncrement: (link: Link) => void;
  onDelete: (link: Link) => void;
};

export function CounterCard({
  counter,
  disabled,
  onIncrement,
  onDelete,
}: CounterCardProps) {
  const incrementLink = counter.links.increment;
  const deleteLink = counter.links.delete;

  return (
    <article
      className="flex flex-col items-center gap-5 rounded-lg border-t-8 bg-card p-6 shadow-lg"
      style={{ borderTopColor: counter.color }}
    >
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <span
          className="h-3 w-3 rounded-full"
          style={{ backgroundColor: counter.color }}
          aria-hidden="true"
        />
        <span className="font-mono">{counter.color}</span>
      </div>
      <div className="text-5xl font-bold" aria-label={`Value ${counter.value}`}>
        {counter.value}
      </div>
      {/* Render each action only when the server advertises its relation,
          rather than assuming every counter state permits mutations. */}
      {(incrementLink || deleteLink) && (
        <div className="flex gap-2">
          {incrementLink && (
            <Button
              disabled={disabled}
              onClick={() => onIncrement(incrementLink)}
              variant="outline"
              style={{ borderColor: counter.color }}
            >
              Increment Counter
            </Button>
          )}
          {deleteLink && (
            <Button
              aria-label={`Delete ${counter.color} counter`}
              disabled={disabled}
              onClick={() => onDelete(deleteLink)}
              size="icon"
            >
              {/* The accessible label identifies the exact card while the
                  compact icon keeps neighboring counter actions balanced. */}
              <Trash2 aria-hidden="true" />
            </Button>
          )}
        </div>
      )}
    </article>
  );
}
