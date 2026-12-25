export const baseHref = (id: number) => `/knowledge-bases/${id}`;
export const pageHref = (baseId: number, pageId: number) => `${baseHref(baseId)}/pages/${pageId}`;

export function routeId(value: string): number | null {
  const id = Number(value);
  return /^[1-9]\d*$/.test(value) && Number.isSafeInteger(id) ? id : null;
}
