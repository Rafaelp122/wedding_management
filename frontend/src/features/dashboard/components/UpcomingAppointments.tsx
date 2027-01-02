import { Link } from "react-router-dom";
import { Calendar } from "lucide-react";
import { EmptySectionState, SectionCard } from "@/components/layouts";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useSchedulerEventsList } from "@/api/generated/v1/endpoints/scheduler/scheduler";

const formatEventTime = (dateStr: string) => {
  const date = new Date(dateStr);
  const today = new Date();
  const tomorrow = new Date();
  tomorrow.setDate(today.getDate() + 1);

  const isToday = date.toDateString() === today.toDateString();
  const isTomorrow = date.toDateString() === tomorrow.toDateString();

  const time = date.toLocaleTimeString("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "UTC",
  });

  if (isToday) return `HOJE, ${time}`;
  if (isTomorrow) return `AMANHÃ, ${time}`;

  return (
    date
      .toLocaleDateString("pt-BR", {
        day: "2-digit",
        month: "short",
        timeZone: "UTC",
      })
      .toUpperCase() + `, ${time}`
  );
};

export function UpcomingAppointments() {
  const now = new Date().toISOString();

  const { data: eventsRes, isLoading } = useSchedulerEventsList({
    limit: 100,
  });

  const events = (eventsRes?.data?.items ?? [])
    .filter((e) => e.start_time >= now)
    .sort((a, b) => a.start_time.localeCompare(b.start_time))
    .slice(0, 5);

  return (
    <SectionCard
      icon={Calendar}
      title="Agenda"
      count={events.length}
      headerAction={
        <Button asChild variant="link" size="sm" className="p-0 h-auto">
          <Link to="/scheduler">Ver calendário</Link>
        </Button>
      }
      className="h-full"
      contentClassName="flex-1 overflow-y-auto min-h-[260px]"
    >
      {isLoading ? (
        <div className="space-y-5">
          {[...Array(3)].map((_, i) => (
            <div key={i} className="flex gap-4">
              <Skeleton className="size-3 rounded-full mt-1 shrink-0" />
              <div className="space-y-1.5 flex-1">
                <Skeleton className="h-3 w-20" />
                <Skeleton className="h-4 w-48" />
                <Skeleton className="h-3 w-32" />
              </div>
            </div>
          ))}
        </div>
      ) : events.length === 0 ? (
        <EmptySectionState
          icon={Calendar}
          title="Nenhum evento próximo."
          description="Os próximos compromissos da assessoria aparecerão aqui."
          variant="compact"
        />
      ) : (
        <div className="relative border-l-2 border-border ml-2.5 space-y-6">
          {events.map((event, idx) => {
            const isFirst = idx === 0;
            return (
              <div key={event.uuid} className="relative pl-6">
                <span
                  className={`absolute -left-[7px] top-1 size-3 rounded-full ring-4 ring-card ${
                    isFirst ? "bg-primary" : "bg-muted-foreground/40"
                  }`}
                />
                <div className="flex flex-col">
                  <span
                    className={`text-xs font-bold mb-1 ${
                      isFirst ? "text-primary" : "text-muted-foreground"
                    }`}
                  >
                    {formatEventTime(event.start_time)}
                  </span>
                  <span className="font-medium text-foreground text-sm">
                    {event.title}
                  </span>
                  {event.description ? (
                    <span className="text-xs text-muted-foreground mt-1 line-clamp-1">
                      {event.description}
                    </span>
                  ) : null}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </SectionCard>
  );
}
