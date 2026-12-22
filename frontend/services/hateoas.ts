export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface Link {
  href: string;
  method: HttpMethod;
}

export type Links = Record<string, Link>;

export interface Page<T> {
  items: T[];
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
  links: Links;
}

// Restrict client link following to same-origin relative paths so a malformed
// or untrusted response cannot redirect requests to another origin.
function isSameOriginRelativePath(href: string): boolean {
  if (!href.startsWith("/") || href.startsWith("//")) {
    return false;
  }
  for (let index = 0; index < href.length; index += 1) {
    const code = href.charCodeAt(index);
    if (code <= 0x1f || code === 0x7f) {
      return false;
    }
  }
  try {
    const base = "http://localhost";
    return new URL(href, base).origin === base;
  } catch {
    return false;
  }
}

export function validateLink(
  link: Link,
  allowedMethods?: readonly HttpMethod[],
): Link {
  if (!isSameOriginRelativePath(link.href)) {
    throw new Error(`Invalid link href: ${link.href}`);
  }
  if (allowedMethods && !allowedMethods.includes(link.method)) {
    throw new Error(`Unexpected link method: ${link.method}`);
  }
  return link;
}
