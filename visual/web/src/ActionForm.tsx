import {
  Checkbox,
  FormControl,
  FormControlLabel,
  FormHelperText,
  InputLabel,
  MenuItem,
  Select,
  Stack,
  TextField,
} from "@mui/material";
import type { ActionDef, ActionField, FieldValues } from "./api";

interface ActionFormProps {
  action: ActionDef;
  values: FieldValues;
  onChange: (name: string, value: string | boolean) => void;
}

function renderField(
  field: ActionField,
  value: string | boolean | undefined,
  onChange: (name: string, value: string | boolean) => void,
) {
  if (field.kind === "flag") {
    return (
      <FormControl key={field.name}>
        <FormControlLabel
          control={
            <Checkbox
              checked={Boolean(value)}
              onChange={(e) => onChange(field.name, e.target.checked)}
            />
          }
          label={field.label}
        />
        <FormHelperText>{field.help}</FormHelperText>
      </FormControl>
    );
  }

  if (field.kind === "choice") {
    const labelId = `${field.name}-label`;
    return (
      <FormControl key={field.name} fullWidth required={field.required}>
        <InputLabel id={labelId}>{field.label}</InputLabel>
        <Select
          labelId={labelId}
          label={field.label}
          value={typeof value === "string" ? value : ""}
          onChange={(e) => onChange(field.name, e.target.value)}
        >
          {!field.required && <MenuItem value="">None</MenuItem>}
          {(field.choices ?? []).map((choice) => (
            <MenuItem key={choice} value={choice}>
              {choice}
            </MenuItem>
          ))}
        </Select>
        <FormHelperText>{field.help}</FormHelperText>
      </FormControl>
    );
  }

  return (
    <TextField
      key={field.name}
      label={field.label}
      required={field.required}
      helperText={field.help}
      fullWidth
      value={typeof value === "string" ? value : ""}
      onChange={(e) => onChange(field.name, e.target.value)}
    />
  );
}

export function ActionForm({ action, values, onChange }: ActionFormProps) {
  return (
    <Stack spacing={2.5}>
      {action.fields.map((field) =>
        renderField(field, values[field.name], onChange),
      )}
    </Stack>
  );
}
