import { queryOptions } from "@tanstack/react-query";

import {
  approveEditorialDraft,
  createEditorialNews,
  generateEditorialDraft,
  listEditorialDrafts,
  listEditorialNews,
  rejectEditorialDraft,
  updateEditorialDraft,
} from "./api/generated/sdk.gen";
import type { NewsCreate } from "./api/generated/types.gen";
import { unwrap } from "./api/unwrap";

export const editorialNewsQuery = queryOptions({
  queryKey: ["editorial", "news"],
  queryFn: () => unwrap(listEditorialNews({ throwOnError: true })),
});

export const editorialDraftsQuery = queryOptions({
  queryKey: ["editorial", "drafts"],
  queryFn: () => unwrap(listEditorialDrafts({ throwOnError: true })),
});

export const createNews = (input: NewsCreate) =>
  unwrap(createEditorialNews({ body: input, throwOnError: true }));

export const generateDraft = (replaceExisting: boolean) =>
  unwrap(generateEditorialDraft({ body: { replace_existing: replaceExisting }, throwOnError: true }));

export const updateDraft = (draftId: number, content: string, theme: string, imageUrl: string | null) =>
  unwrap(
    updateEditorialDraft({
      path: { draft_id: draftId },
      body: { content, theme, image_url: imageUrl },
      throwOnError: true,
    })
  );

export const approveDraft = (draftId: number, dryRun: boolean) =>
  unwrap(
    approveEditorialDraft({
      path: { draft_id: draftId },
      body: { dry_run: dryRun },
      throwOnError: true,
    })
  );

export const rejectDraft = (draftId: number) =>
  unwrap(rejectEditorialDraft({ path: { draft_id: draftId }, throwOnError: true }));
