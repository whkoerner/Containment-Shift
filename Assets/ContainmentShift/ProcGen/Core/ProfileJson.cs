using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace ContainmentShift.ProcGen
{
    // Profile files use only objects, arrays, strings and integers. Keep the grammar strict on every backend.
    internal sealed class ProfileJson
    {
        private readonly string text;
        private int position;

        private ProfileJson(string text) { this.text = text; }

        internal static object Read(string text)
        {
            var reader = new ProfileJson(text);
            object result = reader.Value(0);
            if (reader.Peek() != '\0' || reader.position != text.Length)
                throw reader.Invalid("Trailing content");
            return result;
        }

        private object Value(int depth)
        {
            if (depth >= 12) throw Invalid("Excessive nesting");
            switch (Peek())
            {
                case '{': return Object(depth + 1);
                case '[': return Array(depth + 1);
                case '"': return String();
                default: return Integer();
            }
        }

        private Dictionary<string, object> Object(int depth)
        {
            Expect('{');
            var fields = new Dictionary<string, object>(StringComparer.Ordinal);
            if (Take('}')) return fields;
            do
            {
                string name = String();
                Expect(':');
                if (!fields.TryAdd(name, Value(depth)))
                    throw Invalid($"Duplicate member {name}");
            } while (Take(','));
            Expect('}');
            return fields;
        }

        private List<object> Array(int depth)
        {
            Expect('[');
            var items = new List<object>();
            if (Take(']')) return items;
            do { items.Add(Value(depth)); } while (Take(','));
            Expect(']');
            return items;
        }

        private string String()
        {
            Expect('"');
            var result = new StringBuilder();
            while (position < text.Length)
            {
                char next = text[position++];
                if (next == '"') return result.ToString();
                if (next < ' ') throw Invalid("Unescaped control character");
                if (next != '\\')
                {
                    result.Append(next);
                    continue;
                }
                if (position == text.Length) throw Invalid("Unterminated escape");
                switch (text[position++])
                {
                    case '"': result.Append('"'); break;
                    case '\\': result.Append('\\'); break;
                    case '/': result.Append('/'); break;
                    case 'b': result.Append('\b'); break;
                    case 'f': result.Append('\f'); break;
                    case 'n': result.Append('\n'); break;
                    case 'r': result.Append('\r'); break;
                    case 't': result.Append('\t'); break;
                    case 'u':
                        if (text.Length - position < 4 || !ushort.TryParse(text.Substring(position, 4),
                            NumberStyles.AllowHexSpecifier, CultureInfo.InvariantCulture, out ushort unit))
                            throw Invalid("Invalid Unicode escape");
                        result.Append((char)unit);
                        position += 4;
                        break;
                    default: throw Invalid("Invalid string escape");
                }
            }
            throw Invalid("Unterminated string");
        }

        private int Integer()
        {
            int start = position;
            if (position < text.Length && text[position] == '-') position++;
            if (position == text.Length || text[position] < '0' || text[position] > '9')
                throw Invalid("Expected an integer");
            if (text[position++] != '0')
                while (position < text.Length && text[position] >= '0' && text[position] <= '9') position++;
            if (!int.TryParse(text.Substring(start, position - start), NumberStyles.AllowLeadingSign,
                CultureInfo.InvariantCulture, out int value))
                throw Invalid("Integer is out of range");
            return value;
        }

        private char Peek()
        {
            while (position < text.Length && (text[position] == ' ' || text[position] == '\t' ||
                text[position] == '\n' || text[position] == '\r')) position++;
            return position == text.Length ? '\0' : text[position];
        }

        private bool Take(char expected)
        {
            if (Peek() != expected) return false;
            position++;
            return true;
        }

        private void Expect(char expected)
        {
            if (!Take(expected)) throw Invalid($"Expected {expected}");
        }

        private FormatException Invalid(string message) => new FormatException($"{message} at character {position}.");
    }
}
