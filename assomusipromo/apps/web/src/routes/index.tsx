import { createFileRoute } from "@tanstack/react-router";

import { EditorialDashboard } from "@/components/editorial-dashboard";

export const Route = createFileRoute("/")({
  component: EditorialDashboard,
});
