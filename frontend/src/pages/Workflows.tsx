import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ErrorNotice, Loading, PageTitle } from "../components/common";
import { workflowCards } from "./workflow-cards";

type Entry = { id: string; entry: "studio" | "chat" };

export default function Workflows() {
  const catalog = useQuery({
    queryKey: ["creation-workflows"],
    queryFn: () => api<Entry[]>("/creation/workflows"),
  });
  const cards = workflowCards.filter((card) =>
    catalog.data?.some((row) => row.id === card.id && row.entry === card.entry),
  );
  return (
    <div className="workflow-page">
      <PageTitle eyebrow="PRODUCE" title="Workflows">
        Choose what you want to make. Review the brief and add your sources
        before starting.
      </PageTitle>
      <ErrorNotice error={catalog.error} />
      {catalog.isPending && <Loading />}
      {catalog.isSuccess && !cards.length && (
        <p>No compatible workflows are installed.</p>
      )}
      <div className="workflow-grid">
        {cards.map((card) => (
          <Link
            key={card.id}
            className="workflow-card"
            to={
              card.entry === "studio" ? card.path : "/chat?workflow=" + card.id
            }
          >
            <div className="workflow-format">
              <card.icon size={22} />
              {card.detail}
            </div>
            <h2>{card.title}</h2>
            <p>{card.description}</p>
            <span>
              {card.entry === "studio" ? "Open Studio" : "Draft in Chat"}{" "}
              <ArrowUpRight size={17} />
            </span>
          </Link>
        ))}
      </div>
      <p className="workflow-note">
        Working on an existing cut? <Link to="/studio">Find it in Studio</Link>.
        Finished files are in <Link to="/library">Library</Link>.
      </p>
    </div>
  );
}
