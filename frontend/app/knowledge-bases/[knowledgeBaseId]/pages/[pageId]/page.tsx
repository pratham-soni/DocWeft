import { notFound } from "next/navigation";
import { DocWeftScreen } from "../../../../docweft-screen";
import { routeId } from "../../../../routes";

export default async function ExtractedPage({ params }: {
  params: Promise<{ knowledgeBaseId: string; pageId: string }>;
}) {
  const route = await params;
  const knowledgeBaseId = routeId(route.knowledgeBaseId);
  const pageId = routeId(route.pageId);
  if (knowledgeBaseId === null || pageId === null) notFound();
  return <DocWeftScreen knowledgeBaseId={knowledgeBaseId} pageId={pageId} />;
}
