import { notFound } from "next/navigation";
import { DocWeftScreen } from "../../docweft-screen";
import { routeId } from "../../routes";

export default async function KnowledgeBasePage({ params }: {
  params: Promise<{ knowledgeBaseId: string }>;
}) {
  const knowledgeBaseId = routeId((await params).knowledgeBaseId);
  if (knowledgeBaseId === null) notFound();
  return <DocWeftScreen knowledgeBaseId={knowledgeBaseId} />;
}
