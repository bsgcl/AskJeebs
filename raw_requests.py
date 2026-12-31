"""Generic, explicitly opted-in raw request construction. No tool-specific semantics."""
import json
import math

class ArgumentError(ValueError):
    pass

def raw_arguments(mapping,key,question,schema):
    if mapping is None:return None
    if not isinstance(mapping,dict):raise ArgumentError('raw_request_tools must map server:tool keys to argument names')
    if key not in mapping:return None
    destination=mapping[key]
    props=schema.get('properties',{}) if isinstance(schema,dict) else {}
    if not isinstance(destination,str) or not destination or destination not in props:
        raise ArgumentError('Raw request destination is not declared by the selected tool schema')
    kind=props[destination].get('type') if isinstance(props[destination],dict) else None
    if kind!='string' and not (isinstance(kind,list) and 'string' in kind):
        raise ArgumentError('Raw request destination must accept a string')
    if question.lstrip().startswith('{'):
        args=json.loads(question)
        if not isinstance(args,dict):raise ArgumentError('Explicit arguments must be a JSON object')
        return args
    if not question.strip():raise ArgumentError('Enter a request after the selector')
    return {destination:question}


def json_equal(a,b):
    if isinstance(a,bool) or isinstance(b,bool):return type(a) is type(b) and a==b
    if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(json_equal(a[k],b[k]) for k in a)
    if isinstance(a,list) and isinstance(b,list):return len(a)==len(b) and all(json_equal(x,y) for x,y in zip(a,b))
    return a==b

def validate_schema(value,schema,root=None,depth=0):
    """Bounded fail-closed JSON Schema validator for supported assertions; no coercion."""
    if depth>24:raise ArgumentError('Schema nesting limit')
    root=schema if root is None else root
    if schema is True:return
    if schema is False:raise ArgumentError('Forbidden argument')
    if not isinstance(schema,dict):raise ArgumentError('Invalid schema')
    known={'type','properties','required','additionalProperties','items','enum','const','minimum','maximum','exclusiveMinimum','exclusiveMaximum','minLength','maxLength','minItems','maxItems','uniqueItems','minProperties','maxProperties','anyOf','oneOf','allOf','$ref','$defs','definitions','description','title','default','examples','format','$schema','deprecated','readOnly','writeOnly'}
    if set(schema)-known:raise ArgumentError('Unsupported schema assertion')
    if '$ref' in schema:
        ref=schema['$ref']
        if not isinstance(ref,str) or not ref.startswith('#/'):raise ArgumentError('External schema reference forbidden')
        target=root
        try:
            for part in ref[2:].split('/'):target=target[part.replace('~1','/').replace('~0','~')]
        except (KeyError,TypeError):raise ArgumentError('Invalid schema reference')
        validate_schema(value,target,root,depth+1)
    for key in ('allOf','anyOf','oneOf'):
        if key in schema:
            variants=schema[key]
            if not isinstance(variants,list) or len(variants)>32:raise ArgumentError('Invalid alternatives')
            passed=0
            for sub in variants:
                try:validate_schema(value,sub,root,depth+1);passed+=1
                except ArgumentError:pass
            if (key=='allOf' and passed!=len(variants)) or (key=='anyOf' and not passed) or (key=='oneOf' and passed!=1):raise ArgumentError('Schema alternative mismatch')
    kinds={'object':isinstance(value,dict),'array':isinstance(value,list),'string':isinstance(value,str),'integer':type(value) is int,'number':type(value) in (int,float) and math.isfinite(value),'boolean':type(value) is bool,'null':value is None}
    typ=schema.get('type')
    if typ is not None:
        types=typ if isinstance(typ,list) else [typ]
        if not any(kinds.get(t,False) for t in types):raise ArgumentError('Argument type mismatch')
    if 'const' in schema and not json_equal(value,schema['const']):raise ArgumentError('Argument constant mismatch')
    if 'enum' in schema and not any(json_equal(value,item) for item in schema['enum']):raise ArgumentError('Argument enum mismatch')
    if isinstance(value,dict):
        props=schema.get('properties',{})
        if not isinstance(props,dict):raise ArgumentError('Invalid properties')
        if not set(schema.get('required',[])).issubset(value):raise ArgumentError('Missing required arguments')
        for k,v in value.items():
            if k in props:validate_schema(v,props[k],root,depth+1)
            else:
                extra=schema.get('additionalProperties',True)
                if extra is False:raise ArgumentError('Unknown argument')
                if isinstance(extra,dict):validate_schema(v,extra,root,depth+1)
        if len(value)<schema.get('minProperties',0) or len(value)>schema.get('maxProperties',1000):raise ArgumentError('Object size constraint')
    if isinstance(value,list):
        if len(value)<schema.get('minItems',0) or len(value)>schema.get('maxItems',1000):raise ArgumentError('Array size constraint')
        if schema.get('uniqueItems') and len({json.dumps(x,sort_keys=True) for x in value})!=len(value):raise ArgumentError('Duplicate array values')
        for item in value:validate_schema(item,schema.get('items',True),root,depth+1)
    if isinstance(value,str) and (len(value)<schema.get('minLength',0) or len(value)>schema.get('maxLength',32000)):raise ArgumentError('String size constraint')
    if type(value) in (int,float):
        if not math.isfinite(value):raise ArgumentError('Nonfinite number')
        if 'minimum' in schema and value<schema['minimum'] or 'maximum' in schema and value>schema['maximum']:raise ArgumentError('Number out of range')
        if 'exclusiveMinimum' in schema and value<=schema['exclusiveMinimum'] or 'exclusiveMaximum' in schema and value>=schema['exclusiveMaximum']:raise ArgumentError('Number out of range')

def validate_arguments(args,schema):
    try: size=len(json.dumps(args,allow_nan=False).encode())
    except (ValueError,TypeError): raise ArgumentError('Invalid JSON argument value')
    if not isinstance(args,dict) or size>32768:raise ArgumentError('Argument size/type limit')
    # Top-level generated arguments may only name actual declared schema properties.
    if isinstance(schema,dict) and 'properties' in schema and set(args)-set(schema['properties']):raise ArgumentError('Undeclared tool argument')
    validate_schema(args,schema)
