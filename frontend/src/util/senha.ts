/** As mesmas regras que a API aplica (validacao.py), para avisar antes de enviar. */
export const REGRAS_SENHA = [
  { texto: "8 a 64 caracteres", ok: (s: string) => s.length >= 8 && s.length <= 64 },
  { texto: "uma letra maiúscula", ok: (s: string) => /\p{Lu}/u.test(s) },
  { texto: "uma letra minúscula", ok: (s: string) => /\p{Ll}/u.test(s) },
  { texto: "um número", ok: (s: string) => /\p{N}/u.test(s) },
  { texto: "um caractere especial, como ! @ # ou $", ok: (s: string) => /[^\p{L}\p{N}\s]/u.test(s) },
];

export function senhaValida(senha: string): boolean {
  return REGRAS_SENHA.every((regra) => regra.ok(senha));
}

export const EMAIL_UFRPE = /^[a-z0-9]+(?:[._-][a-z0-9]+)*@ufrpe\.br$/;

export function emailValido(email: string): boolean {
  return EMAIL_UFRPE.test(email.trim().toLowerCase());
}
