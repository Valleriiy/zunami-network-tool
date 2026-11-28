from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator, ValidationError
from pydantic_core import PydanticCustomError
from typing import Annotated, Literal
import re

Status = Literal["active", "inactive", "unknown"]
Criticality = Literal["high", "medium", "low", "unknown"]
Id = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}$")]
Load = Annotated[int, Field(strict=True, ge=0, le=1_000_000_000)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("name", check_fields=False)
    @classmethod
    def validate_name(cls, v:str) -> str:
        value = v.strip()

        if not 1 <= len(value) <= 64:
            raise ValueError("Name must be between 1 and 64 characters long")
        if not re.fullmatch(r"[\w .()-]+", value):
            raise ValueError("Name contains invalid characters")
        
        return value


class Link(Record):
    source: Id
    target: Id
    load_kbps: Load|None = None

class Host(Record):
    id: Id
    name: str
    status: Status = "unknown"

class Service(Record):
    id: Id
    name: str
    host_id: Id
    status: Status = "unknown"
    criticality: Criticality = "unknown"


class Graph(Record):
    schema_version: str = "1.0"
    hosts: list[Host] = Field(min_length=1, max_length=100)
    services: list[Service] = Field(min_length=0, max_length=300)
    links: list[Link] = Field(min_length=0, max_length=1000)

    # проверка Graph
    @model_validator(mode="after")
    def check_graph_refs(self):
        validate_graph_refs(self)
        return self



# функция проверки Graph
def validate_graph_refs(graph: Graph) -> None:
    errors = []

    def add_error(loc, value, msg):
        errors.append({
            "type":  PydanticCustomError("graph_reference", msg),
            "loc":   loc,
            "input": value,    
        })

    # Проверка hosts
    host_ids = set()
    for i, host in enumerate(graph.hosts):
        if host.id in host_ids:
            add_error(
                ("hosts", i, "id"),
                host.id,
                f"Dublicate host id '{host.id}'")
        host_ids.add(host.id)

    # Проверка services
    service_ids = set()
    for i, serv in enumerate(graph.services):
        if serv.id in service_ids:
            add_error(
                ("services", i, "id"),
                serv.id,
                f"Dublicate service id '{serv.id}'"
            )
        service_ids.add(serv.id)

        if serv.host_id not in host_ids:
            add_error(
                ("services", i, "host_id"),
                serv.host_id,
                f"Host '{serv.host_id}' does not exist"
            )

        if serv.id in host_ids:
            add_error(
                ("services", i, "id"),
                serv.id,
                f"Service id '{serv.id}' confilcts with host id"
            )

    # Проверка links
    seen_links = set()
    for i, link in enumerate(graph.links):
        if link.source not in host_ids:
            add_error(
                ("links", i, "source"),
                link.source,
                f"Source host '{link.source}' does not exist"
            )
        if link.target not in host_ids:
            add_error(
                ("links", i, "target"),
                link.target,
                f"Target host '{link.target}' does not exist"
            )
    
        if link.source == link.target:
            add_error(
                ("links", i),
                link.model_dump(),
                f"Link from '{link.source}' to '{link.target}' is a self-loop"
            )

        if (link.source, link.target) in seen_links:
            add_error(
                ("links", i),
                link.model_dump(),
                f"Dublicate link between '{link.source}' and '{link.target}'"
            )

        seen_links.add((link.source, link.target))

    if errors:
        raise ValidationError.from_exception_data(title="Graph", line_errors=errors)

