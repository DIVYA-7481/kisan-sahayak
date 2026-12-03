import Card from "./Card.jsx";
import { cn } from "../lib/cn.js";

export default function ChartCard({
  title,
  description,
  action,
  children,
  height = 280,
  note,
  className,
  bodyClassName,
}) {
  return (
    <Card title={title} description={description} actions={action} className={className} bodyClassName={cn("p-4", bodyClassName)}>
      <div style={{ height }} className="w-full">
        {children}
      </div>
      {note && <p className="mt-2 px-1 text-xs leading-relaxed text-muted">{note}</p>}
    </Card>
  );
}
